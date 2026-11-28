// v0.4.84 The niche's script starter: a structure to write to (the parts, what each one is for and the
// questions your sources must answer). It holds no facts and is never put into your script by itself.
import React from "react";
import { ListTree, Copy, Download, Check } from "lucide-react";
import { nicheOf, useNiches, NICHE_ICONS } from "./NichePicker.jsx";

export default function ScriptStarter({ project }) {
  const niches = useNiches();
  const n = nicheOf(project, niches);
  const [copied, setCopied] = React.useState(false);
  const [open, setOpen] = React.useState(false);
  if (!n?.starter?.sections?.length) return null;
  const Icon = NICHE_ICONS[n.icon] || ListTree;
  const url = `/api/niches/${encodeURIComponent(n.key)}/starter.md`;
  const copy = async () => {
    try {
      const text = await fetch(url, { credentials: "same-origin" }).then((r) => r.text());
      await navigator.clipboard.writeText(text);
      setCopied(true);
      setTimeout(() => setCopied(false), 1800);
    } catch {
      setCopied(false);
    }
  };
  return (
    <div className="content-card script-starter">
      <div className="mini-icon">
        <Icon size={19} />
      </div>
      <h3>{n.label} script starter</h3>
      <p>{n.starter.about}</p>
      <button className="text-link" aria-expanded={open} onClick={() => setOpen(!open)}>
        {open ? "Hide the outline" : `Show the outline (${n.starter.sections.length} parts)`}
      </button>
      {open && (
        <ol className="starter-outline">
          {n.starter.sections.map((s) => (
            <li key={s.heading}>
              <b>{s.heading}</b>
              <span>{s.purpose}</span>
              <ul>
                {s.prompts.map((q) => (
                  <li key={q}>{q}</li>
                ))}
              </ul>
            </li>
          ))}
        </ol>
      )}
      <div className="st-actions">
        <button className="btn" onClick={copy}>
          {copied ? <Check size={13} /> : <Copy size={13} />} {copied ? "Copied" : "Copy outline"}
        </button>
        <a className="btn" href={`${url}?download=1`} download>
          <Download size={13} /> .md
        </a>
      </div>
      <p className="micro-note">
        Structure and questions only: write every part from your own reviewed sources. The &gt; notes are not narration; delete them before you record.
      </p>
    </div>
  );
}
