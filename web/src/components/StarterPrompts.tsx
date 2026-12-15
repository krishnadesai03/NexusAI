"use client";

import { Icon, type IconName } from "@/components/Icon";

const STARTER_PROMPTS: ReadonlyArray<{ agent: string; icon: IconName; question: string }> = [
  {
    agent: "Company knowledge",
    icon: "book-open",
    question: "I’m planning a client trip. What travel expenses are covered, and which ones need approval?",
  },
  {
    agent: "Team performance",
    icon: "activity",
    question: "How has the Engineering team’s completed work changed over the last three sprints?",
  },
  {
    agent: "Company database",
    icon: "database",
    question: "Break down support tickets by priority and show how many have been resolved.",
  },
  {
    agent: "Communication",
    icon: "message-square",
    question: "Draft a Slack message thanking the team for their hard work this week.",
  },
];

export function StarterPrompts({ onSelect }: { onSelect: (question: string) => void }) {
  return (
    <section className="starter-prompts" aria-labelledby="starter-prompts-title">
      <div className="starter-prompts-heading">
        <h2 id="starter-prompts-title">Start with an example</h2>
        <p>Select one to place it in the message box. You can edit it before sending.</p>
      </div>
      <div className="starter-prompt-grid">
        {STARTER_PROMPTS.map((prompt) => (
          <button
            className="starter-prompt-card"
            key={prompt.agent}
            type="button"
            onClick={() => onSelect(prompt.question)}
          >
            <span className="starter-prompt-icon">
              <Icon name={prompt.icon} />
            </span>
            <span className="starter-prompt-copy">
              <span className="starter-prompt-agent">{prompt.agent}</span>
              <span className="starter-prompt-question">{prompt.question}</span>
            </span>
            <span className="starter-prompt-arrow">
              <Icon name="arrow-right" />
            </span>
          </button>
        ))}
      </div>
    </section>
  );
}
