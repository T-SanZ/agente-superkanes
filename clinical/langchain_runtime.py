"""LangChain model and tools over the existing instrumented Azure client."""
import json
from typing import Any
from langchain_core.language_models.chat_models import BaseChatModel
from langchain_core.messages import AIMessage, ToolMessage, convert_to_openai_messages
from langchain_core.outputs import ChatGeneration, ChatResult
from langchain_core.tools import StructuredTool
from langchain_core.utils.function_calling import convert_to_openai_tool
from pydantic import Field
from clinical.tools import TOOLS


class ClinicalChatModel(BaseChatModel):
    client: Any = Field(exclude=True)
    deployment: str
    reasoning_effort: str | None = None

    @property
    def _llm_type(self):
        return 'superkanes-azure-instrumented'

    def bind_tools(self, tools, **kwargs):
        return self.bind(tools=[convert_to_openai_tool(t, strict=True) for t in tools], **kwargs)

    def _generate(self, messages, stop=None, run_manager=None, **kwargs):
        response = self.client.chat.completions.create(
            model=self.deployment, messages=convert_to_openai_messages(messages),
            max_completion_tokens=3000,
            **({'reasoning_effort': self.reasoning_effort} if self.reasoning_effort else {}),
            **kwargs)
        choice = response.choices[0]
        calls = getattr(choice.message, 'tool_calls', None) or []
        parsed = [{'id': c.id, 'name': c.function.name,
                   'args': json.loads(c.function.arguments), 'type': 'tool_call'} for c in calls]
        message = AIMessage(content=choice.message.content or '', tool_calls=parsed,
                            response_metadata={'finish_reason': choice.finish_reason})
        return ChatResult(generations=[ChatGeneration(message=message)])


def clinical_tools(toolbox):
    def build(spec):
        function = spec['function']
        def execute(**arguments):
            return toolbox.execute(function['name'], json.dumps(arguments, ensure_ascii=False))
        return StructuredTool.from_function(execute, name=function['name'],
            description=function['description'], args_schema=function['parameters'])
    return {tool.name: tool for tool in map(build, TOOLS)}
