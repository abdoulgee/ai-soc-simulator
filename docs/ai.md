# AI provider (optional)

Scenarios, investigations and scores work without AI. With a provider, the application can:

- **Vary an exercise.** On the scenario page, choose "Variation written by AI". The model chooses
  details and timing for the approved actions. This works for "Suspicious SSH logins" and
  "Unexpected file changes".
- **Explain your results.** After you submit an investigation, choose "Explain my results".

AI cannot run commands, add actions, or change a score.

> Tested with a stand-in server and with the official Anthropic SDK on a simulated network.
> **Not yet tested with a real model.**

## Set it up

Open **AI Providers**. One provider can be saved at a time.

### A model on this computer

1. Install and start a server with the Chat Completions API, such as Ollama, LM Studio or llama.cpp,
   and download a model.
2. Choose "Local model or compatible server". Enter the address, for example
   `http://127.0.0.1:11434/v1` for Ollama, and the exact model name.
3. Choose "Save and check".

Nothing leaves your computer. Small models may not follow the plan rules. The exercise then does not
start, and you can use the fixed plan.

### A compatible server on another computer

Same steps, but the address must start with `https://`. Enter an API key if the server needs one.

### Claude

1. Create an API key in the Claude Console. Requests are charged to that account.
2. Choose "Claude (Anthropic)", enter the key and keep or change the model.

The suggested model, `claude-opus-5-6`, requires that Anthropic keeps requests for 30 days. An
organisation with zero data retention must choose another model. For models that support it, the
application also turns on Anthropic's server-side fallback: if the chosen model declines a request,
another Claude model may answer. The name shown with an explanation is the model that answered.

## What is sent

| Use | Sent | Never sent |
| --- | --- | --- |
| Check | Nothing except the API key. It asks for the list of models. | |
| Vary an exercise | Scenario name, description, objectives, permitted actions, rules and the fixed plan | Your data |
| Explain your results | Scenario name and description, your answers with the correct ones, points, and your written report | Notes, evidence comments, affected systems, Wazuh alerts, synthetic records, passwords |

Do not write personal or confidential details in the report if you use a provider on the internet.

The API key is stored like the Wazuh passwords (see `wazuh.md`). It is never shown again, logged, or
sent to a server other than the one it was entered for.

## Problems

| Message | What to do |
| --- | --- |
| The AI provider rejected the API key | Enter the key again. |
| There is no model …, or the provider does not know it | Check the address, and use one of the suggested names. |
| The AI model did not produce a plan that this scenario permits | Try again, use a larger model, or use the fixed plan. Nothing was run. |
| The AI provider did not answer in time | Local models can be slow. The limit is two minutes for each answer. |
