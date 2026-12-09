"""Offline tests for the agent's failover: fake models stand in for the gateway."""

import httpx
import openai
import pytest
from langchain_core.messages import AIMessage

import agent

REQUEST = httpx.Request("POST", "https://gateway.test/chat/completions")


def refused(status):
    """The error the OpenAI client raises when the gateway answers with `status`."""
    return openai.APIStatusError("refused", response=httpx.Response(status, request=REQUEST), body=None)


class FakeModel:
    """Answers in plain text, or raises the error it was given."""

    def __init__(self, name, error=None):
        self.name, self.error = name, error

    def bind_tools(self, tools):
        return self

    def invoke(self, messages):
        if self.error:
            raise self.error
        return AIMessage(content=f"answer from {self.name}")


@pytest.fixture
def models(monkeypatch):
    """Map model names to the error they raise (None means it works)."""
    errors = {}
    asked = []

    def make_model(name):
        asked.append(name)
        return FakeModel(name, errors.get(name))

    monkeypatch.setattr(agent, "make_model", make_model)
    return errors, asked


def test_working_model_answers_without_failover(models):
    result = agent.ask("hi", "z-ai/glm-5.3")
    assert result["answer"] == "answer from z-ai/glm-5.3"
    assert result["served_by"] == "z-ai/glm-5.3"
    assert result["failover"] is False


@pytest.mark.parametrize("error", [
    refused(400),                               # model renamed or not valid
    refused(503),                               # provider down (after the client's own retry)
    openai.APIConnectionError(request=REQUEST),  # network failure or timeout
])
def test_failed_model_is_rerouted_to_its_backup(models, error):
    errors, asked = models
    errors["z-ai/glm-5.3"] = error
    result = agent.ask("hi", "z-ai/glm-5.3")
    assert asked == ["z-ai/glm-5.3", "deepseek/deepseek-v4-flash"]
    assert result["answer"] == "answer from deepseek/deepseek-v4-flash"
    assert result["served_by"] == "deepseek/deepseek-v4-flash"
    assert result["failover"] is True
    assert "z-ai/glm-5.3 failed" in result["failed_model_error"]


def test_unknown_model_falls_back_to_the_default_backup(models):
    errors, _ = models
    errors["acme/no-such-model"] = refused(400)
    assert agent.ask("hi", "acme/no-such-model")["served_by"] == agent.DEFAULT_BACKUP


def test_both_failing_raises(models):
    errors, _ = models
    errors["deepseek/deepseek-v4-flash"] = refused(503)
    errors["qwen/qwen3.6-plus"] = refused(503)
    with pytest.raises(openai.APIError):
        agent.ask("hi", "deepseek/deepseek-v4-flash")


def test_failover_reason_keeps_only_the_status(models):
    errors, _ = models
    errors["z-ai/glm-5.3"] = openai.APIStatusError(
        "user_id secret-account-123 has no credit",
        response=httpx.Response(402, request=REQUEST), body=None,
    )
    result = agent.ask("hi", "z-ai/glm-5.3")
    assert result["failed_model_error"] == "z-ai/glm-5.3 failed (402)"
