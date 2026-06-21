"""LLM API 客户端封装 - 支持 Claude 和 DeepSeek"""
import json
import time
from pathlib import Path
from typing import Optional, Any, Callable

import anthropic
from anthropic.types import Message, MessageParam, TextBlock, ToolUseBlock

from ..config import config


def extract_text(response: Message) -> str:
    """从响应中提取文本内容，正确处理 thinking block"""
    texts = []
    for block in response.content:
        if block.type == "text":
            texts.append(block.text)
        elif block.type == "thinking":
            # thinking block 内容不直接显示，但记录存在
            pass
    return "\n".join(texts)


def extract_tool_uses(response: Message) -> list[ToolUseBlock]:
    """从响应中提取所有 tool_use 块"""
    return [b for b in response.content if b.type == "tool_use"]


class LLMClient:
    """LLM API 的统一封装层

    支持多种模型（Claude / DeepSeek），兼容 Anthropic SDK。

    支持：
    - 普通对话
    - 流式输出
    - Tool use（手动 agentic loop）
    - Prompt 缓存
    - 扩展思考（extended thinking）
    """

    def __init__(self):
        self.client = anthropic.Anthropic(
            api_key=config.anthropic_api_key,
            timeout=600.0,  # 10 分钟超时，支持长推理
        )
        self.model = config.anthropic_model
        self._cache_control = {"type": "ephemeral"}

    @staticmethod
    def get_text(response: Message) -> str:
        """从响应中提取文本（静态方法，方便各处使用）"""
        return extract_text(response)

    def chat(
        self,
        messages: list[MessageParam],
        system: Optional[str] = None,
        tools: Optional[list[dict]] = None,
        max_tokens: Optional[int] = None,
        thinking: bool = False,
        thinking_budget: Optional[int] = None,
        cache_system: bool = False,
    ) -> Message:
        """发送消息并获取完整回复

        Args:
            messages: 对话历史
            system: 系统提示词
            tools: 工具定义列表
            max_tokens: 最大tokens
            thinking: 是否启用扩展思考
            thinking_budget: 思考预算 tokens
            cache_system: 是否缓存系统提示词
        """
        kwargs = {
            "model": self.model,
            "max_tokens": max_tokens or config.anthropic_max_tokens,
            "messages": messages,
        }

        if system:
            if cache_system:
                kwargs["system"] = [
                    {"type": "text", "text": system, "cache_control": self._cache_control}
                ]
            else:
                kwargs["system"] = system

        if tools:
            kwargs["tools"] = tools

        if thinking:
            kwargs["thinking"] = {
                "type": "enabled",
                "budget_tokens": thinking_budget or config.thinking_budget,
            }

        # 非 Anthropic 模型（如 DeepSeek）使用流式收集响应
        # 避免 SDK 的 _calculate_nonstreaming_timeout 报错
        if not self.model.startswith("claude-"):
            return self._chat_via_stream(**kwargs)

        return self.client.messages.create(**kwargs)

    def _chat_via_stream(self, **kwargs) -> Message:
        """通过流式接口获取完整响应（兼容非 Anthropic 模型）"""
        from anthropic.types import Message, Usage, TextBlock

        kwargs.pop("stream", None)
        full_text = ""
        usage_info = None
        model = kwargs.get("model", self.model)

        with self.client.messages.stream(**kwargs) as stream:
            for text in stream.text_stream:
                full_text += text

        # 获取 usage
        try:
            final = stream.get_final_message()
            usage_info = final.usage
        except Exception:
            usage_info = Usage(input_tokens=0, output_tokens=0)

        return Message(
            id="stream-" + str(int(__import__('time').time() * 1000)),
            content=[TextBlock(type="text", text=full_text)],
            model=model,
            role="assistant",
            stop_reason="end_turn",
            type="message",
            usage=usage_info or Usage(input_tokens=0, output_tokens=0),
        )

    def chat_stream(
        self,
        messages: list[MessageParam],
        system: Optional[str] = None,
        tools: Optional[list[dict]] = None,
        max_tokens: Optional[int] = None,
        thinking: bool = False,
    ):
        """流式对话，返回生成器"""
        kwargs = {
            "model": self.model,
            "max_tokens": max_tokens or config.anthropic_max_tokens,
            "messages": messages,
            "stream": True,
        }

        if system:
            kwargs["system"] = system
        if tools:
            kwargs["tools"] = tools
        if thinking:
            kwargs["thinking"] = {"type": "enabled", "budget_tokens": config.thinking_budget}

        with self.client.messages.stream(**kwargs) as stream:
            for text in stream.text_stream:
                yield text

    def agentic_loop(
        self,
        messages: list[MessageParam],
        system: Optional[str] = None,
        tools: Optional[list[dict]] = None,
        tool_handler: Optional[Callable[[ToolUseBlock], dict]] = None,
        max_turns: int = 10,
        thinking: bool = False,
    ) -> Message:
        """手动 agentic loop：处理 tool call 直到 LLM 结束

        Args:
            messages: 初始消息列表
            system: 系统提示词
            tools: 工具定义
            tool_handler: 工具执行回调，接收 ToolUseBlock，返回结果 dict
            max_turns: 最大对话轮数
            thinking: 是否启用思考模式

        Returns:
            最终的 Message（不含 tool_use）
        """
        current_messages = list(messages)
        turns = 0

        while turns < max_turns:
            response = self.chat(
                messages=current_messages,
                system=system,
                tools=tools,
                thinking=thinking,
            )

            # 检查是否有 tool_use
            tool_uses = extract_tool_uses(response)

            if not tool_uses:
                return response  # 正常结束

            # 将 assistant 消息加入历史
            current_messages.append({
                "role": "assistant",
                "content": [b.to_dict() for b in response.content],
            })

            # 执行所有 tool call
            tool_results = []
            for tool_block in tool_uses:
                if tool_handler:
                    result = tool_handler(tool_block)
                else:
                    result = {"error": "no tool handler"}
                tool_results.append({
                    "type": "tool_result",
                    "tool_use_id": tool_block.id,
                    "content": json.dumps(result, ensure_ascii=False),
                })

            # 将 tool results 加入历史
            current_messages.append({
                "role": "user",
                "content": tool_results,
            })

            turns += 1

        raise RuntimeError(f"Agentic loop 超过最大轮数 {max_turns}")

    def count_tokens(self, text: str) -> int:
        """估算文本 token 数"""
        return self.client.count_tokens(text)


# 全局单例
llm_client = LLMClient()
