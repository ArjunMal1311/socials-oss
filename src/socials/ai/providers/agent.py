"""Agent mode (LLM_PROVIDER=agent, or any command started with `socials agent run`): each call is written as a
task for the coding agent driving the run, and this waits for its answer. See socials.ai.agent_tasks.
"""
from socials.ai import agent_tasks
from socials.ai.media import Text
from socials.ai.providers.base import Capabilities, Provider, ProviderError


class AgentProvider(Provider):
    capabilities = Capabilities(images=True, video=False, json_mode=False)

    def complete(self, parts, expect_json=False, timeout=180, max_retries=3, log=lambda m: None):
        # the caller's timeout is sized for an API; an agent reading 20 frames takes longer, so AGENT_TASK_TIMEOUT rules
        task_id = agent_tasks.write_task(parts, stage=self.cfg.stage, expect_json=expect_json)
        answer = agent_tasks.wait_answer(task_id)
        if answer is None:
            raise ProviderError(f"agent: no answer for task {task_id} in time (AGENT_TASK_TIMEOUT)")
        # no token count from an agent: estimate (about 4 characters a token, about 620 tokens a 512px frame)
        chars = sum(len(p.text) for p in parts if isinstance(p, Text))
        images = sum(1 for p in parts if not isinstance(p, Text))
        self.last_usage = (chars // 4 + images * 620, len(answer) // 4, None, True)
        return answer, None
