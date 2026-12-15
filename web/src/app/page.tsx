"use client";

import { useEffect, useState } from "react";
import { useRouter } from "next/navigation";
import { Icon } from "@/components/Icon";
import { ApiError, listDemoPersonas, selectDemoPersona } from "@/lib/api";
import type { DemoPersona } from "@/lib/types";

const PERSONA_DETAILS: Record<string, { initials: string; label: string; staffNo: string; access: string[] }> = {
  employee: {
    initials: "SR",
    label: "Employee view",
    staffNo: "0004",
    access: ["Company and Engineering knowledge", "Engineering performance data", "Safe employee directory and own profile"],
  },
  executive: {
    initials: "MD",
    label: "Executive view",
    staffNo: "0046",
    access: ["Company-wide and executive knowledge", "Full Engineering performance data", "Full read-only business database"],
  },
};

// These two public demo profiles are product configuration, not runtime data. Rendering them
// locally keeps a sleeping API host from blocking the landing page. The background request below
// still starts warming the API before the visitor selects a profile.
const DEMO_PERSONAS: DemoPersona[] = [
  {
    slug: "sofia-reyes",
    display_name: "Sofia Reyes",
    title: "Software Engineer",
    role: "employee",
    department: "Engineering",
  },
  {
    slug: "matt-davidson",
    display_name: "Matt Davidson",
    title: "Chief Executive Officer",
    role: "executive",
    department: "Executive Office",
  },
];

export default function LandingPage() {
  const router = useRouter();
  const [selected, setSelected] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    // Do not await this request or surface a transient cold-start error on the landing page.
    // Selecting a profile performs the authoritative API request and reports a real error.
    void listDemoPersonas().catch(() => undefined);
  }, []);

  async function continueAs(persona: DemoPersona) {
    setSelected(persona.slug);
    setError(null);
    try {
      await selectDemoPersona(persona.slug);
      router.push("/chat");
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "We could not start this demo session. Please try again.");
      setSelected(null);
    }
  }

  return (
    <main className="landing-page">
      <nav className="landing-nav" aria-label="Company">
        <span className="brand-mark" aria-hidden="true">A</span>
        <span>Alderbrook Systems</span>
        <span className="landing-nav-note">Nexus AI · interactive demo</span>
      </nav>
      <section className="landing-hero">
        <div className="landing-copy">
          <p className="landing-kicker">Nexus AI, the Alderbrook assistant</p>
          <h1>One assistant. What it shows depends on who’s asking.</h1>
          <p className="landing-intro">
            Nexus AI answers from company policies, Jira and Bitbucket activity, and the company database, and drafts
            Slack messages and emails for you to approve. Pick a staff badge to see it from that person’s desk.
          </p>
          <div className="safety-note">
            <Icon name="shield-check" size={18} />
            <p><strong>Safe by design.</strong> Demo messages never reach real Slack or email accounts, and inactive data expires after 24 hours.</p>
          </div>
        </div>
        <div className="persona-section">
          <div className="persona-heading">
            <h2>Choose a badge</h2>
            <p>Each profile has its own access and its own conversation history.</p>
          </div>
          {error && <div className="landing-error" role="alert">{error}</div>}
          <div className="persona-grid">
            {DEMO_PERSONAS.map((persona) => {
              const details = PERSONA_DETAILS[persona.role] ?? {
                initials: persona.display_name.split(" ").map((part) => part[0]).join("").slice(0, 2),
                label: `${persona.role} view`,
                staffNo: "",
                access: [],
              };
              const isSelected = selected === persona.slug;
              return (
                <article className={`badge persona-${persona.role}`} key={persona.slug}>
                  <div className="badge-band">
                    <span>Alderbrook Systems</span>
                    <span className="badge-kind">{details.label}</span>
                  </div>
                  <div className="badge-body">
                    <div className="badge-photo" aria-hidden="true">{details.initials}</div>
                    <h3>{persona.display_name}</h3>
                    <p className="persona-title">{persona.title}</p>
                    <p className="badge-meta">
                      {details.staffNo && `No. ${details.staffNo} · `}
                      {persona.department}
                    </p>
                    <ul className="persona-access">
                      {details.access.map((item) => (
                        <li key={item}>
                          <Icon name="check" />
                          {item}
                        </li>
                      ))}
                    </ul>
                    <button className="persona-button" onClick={() => void continueAs(persona)} disabled={selected !== null}>
                      {isSelected ? "Opening workspace…" : `Continue as ${persona.display_name.split(" ")[0]}`}
                      {!isSelected && <Icon name="arrow-right" />}
                    </button>
                  </div>
                </article>
              );
            })}
          </div>
        </div>
      </section>
      <footer className="landing-footer">
        Alderbrook Systems is a fictional company. All people and data in this demo are synthetic.
      </footer>
    </main>
  );
}
