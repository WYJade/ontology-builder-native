#!/usr/bin/env python3
"""Render top ontology JSON into a self-contained HTML review page."""

from __future__ import annotations

import argparse
import json
from html import escape
from pathlib import Path
from typing import Any


def load_json(path: Path) -> dict[str, Any]:
    try:
        return json.loads(path.read_text(encoding="utf-8-sig"))
    except FileNotFoundError as exc:
        raise SystemExit(f"Top ontology file not found: {path}") from exc
    except json.JSONDecodeError as exc:
        raise SystemExit(f"Invalid JSON in {path}: {exc}") from exc


def normalize_classes(payload: dict[str, Any]) -> list[dict[str, Any]]:
    classmate = payload.get("classmate")
    if isinstance(classmate, list):
        return classmate
    classes = payload.get("classes")
    if isinstance(classes, list):
        return classes
    return []


def normalize_relationships(payload: dict[str, Any]) -> list[dict[str, Any]]:
    relationships = payload.get("relationships")
    if isinstance(relationships, list):
        return relationships
    relations = payload.get("relations")
    if isinstance(relations, list):
        return relations
    return []


def build_mermaid(payload: dict[str, Any]) -> str:
    classes = normalize_classes(payload)
    relationships = normalize_relationships(payload)
    class_name_map = {}
    mermaid_ids: dict[str, str] = {}
    for index, item in enumerate(classes, start=1):
        class_name = str(item.get("name", item.get("id", ""))).strip()
        class_id = str(item.get("id", "")).strip()
        if not class_name:
            continue
        mermaid_id = f"cls_{index}"
        mermaid_ids[class_name] = mermaid_id
        class_name_map[class_name] = class_name
        if class_id and class_id != class_name:
            class_name_map[class_id] = class_name

    lines = ["graph LR"]
    for class_name, mermaid_id in mermaid_ids.items():
        lines.append(f'    {mermaid_id}["{class_name}"]')

    if not relationships:
        lines.append("    empty[\"No relationships defined\"]")
        return "\n".join(lines)

    for rel in relationships:
        source = str(rel.get("source", "")).strip()
        target = str(rel.get("target", "")).strip()
        if not source or not target:
            continue
        relation_types = rel.get("relationtype")
        if isinstance(relation_types, list):
            label = " / ".join(str(item).strip() for item in relation_types if str(item).strip())
        else:
            label = str(rel.get("type", "")).strip()
        label = label or "related_to"
        source_name = class_name_map.get(source, source)
        target_name = class_name_map.get(target, target)
        if source_name not in mermaid_ids:
            mermaid_ids[source_name] = f"cls_extra_{len(mermaid_ids) + 1}"
            lines.append(f'    {mermaid_ids[source_name]}["{source_name}"]')
        if target_name not in mermaid_ids:
            mermaid_ids[target_name] = f"cls_extra_{len(mermaid_ids) + 1}"
            lines.append(f'    {mermaid_ids[target_name]}["{target_name}"]')
        lines.append(
            f"    {mermaid_ids[source_name]} -->|{label}| {mermaid_ids[target_name]}"
        )

    return "\n".join(lines)


def render_class_cards(payload: dict[str, Any]) -> str:
    cards: list[str] = []
    for item in normalize_classes(payload):
        raw_class_id = str(item.get("id", "")).strip()
        class_name = escape(str(item.get("name", raw_class_id)).strip())
        description = escape(str(item.get("description", "")).strip())
        props = item.get("business_ontology_properties_list", [])
        prop_items = []
        if isinstance(props, list):
            for prop in props:
                key = escape(str(prop.get("property_key", "")).strip())
                note = escape(str(prop.get("note", "")).strip())
                if key:
                    if note:
                        prop_items.append(f"<li><strong>{key}</strong>: {note}</li>")
                    else:
                        prop_items.append(f"<li><strong>{key}</strong></li>")
        prop_html = "<ul>" + "".join(prop_items) + "</ul>" if prop_items else "<p>No properties defined.</p>"
        cards.append(
            f"""
            <article class="card">
              <div class="card-head">
                <h3>{class_name}</h3>
                <code>{escape(raw_class_id) if raw_class_id else 'name_only'}</code>
              </div>
              <p>{description}</p>
              <div class="subsection">
                <h4>Business Properties</h4>
                {prop_html}
              </div>
            </article>
            """
        )
    return "\n".join(cards)


def render_relationship_rows(payload: dict[str, Any]) -> str:
    rows: list[str] = []
    for rel in normalize_relationships(payload):
        source = escape(str(rel.get("source", "")).strip())
        target = escape(str(rel.get("target", "")).strip())
        relation_types = rel.get("relationtype")
        if isinstance(relation_types, list):
            rel_text = escape(", ".join(str(item).strip() for item in relation_types if str(item).strip()))
        else:
            rel_text = escape(str(rel.get("type", "")).strip())
        description = escape(str(rel.get("description", "")).strip())
        rows.append(
            f"<tr><td>{source}</td><td>{target}</td><td>{rel_text}</td><td>{description}</td></tr>"
        )
    if not rows:
        rows.append("<tr><td colspan='4'>No relationships defined.</td></tr>")
    return "\n".join(rows)


def render_html(payload: dict[str, Any]) -> str:
    meta = payload.get("meta", {}) if isinstance(payload.get("meta"), dict) else {}
    title = escape(str(meta.get("ontology_name", "Top Ontology Review")).strip() or "Top Ontology Review")
    version = escape(str(meta.get("version", "")).strip())
    status = escape(str(meta.get("status", "")).strip())
    description = escape(str(meta.get("description", "")).strip())
    mermaid_source = build_mermaid(payload)
    embedded_json = escape(json.dumps(payload, ensure_ascii=False, indent=2))

    return f"""<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="utf-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1" />
  <title>{title}</title>
  <script type="module">
    import mermaid from "https://cdn.jsdelivr.net/npm/mermaid@11/dist/mermaid.esm.min.mjs";
    mermaid.initialize({{ startOnLoad: false, theme: "default", securityLevel: "loose" }});

    window.addEventListener("DOMContentLoaded", async () => {{
      await mermaid.run({{ querySelector: ".mermaid" }});

      const openButton = document.getElementById("open-graph-modal");
      const closeButton = document.getElementById("close-graph-modal");
      const modal = document.getElementById("graph-modal");
      const inlineGraph = document.getElementById("ontology-graph-inline");
      const modalGraph = document.getElementById("ontology-graph-modal");

      const closeModal = () => {{
        if (modal?.open) {{
          modal.close();
        }}
      }};

      openButton?.addEventListener("click", async () => {{
        if (!modal || !inlineGraph || !modalGraph) {{
          return;
        }}

        modalGraph.innerHTML = inlineGraph.innerHTML;
        if (!modal.open) {{
          modal.showModal();
        }}
      }});

      closeButton?.addEventListener("click", closeModal);
      modal?.addEventListener("click", (event) => {{
        if (event.target === modal) {{
          closeModal();
        }}
      }});

      window.addEventListener("keydown", (event) => {{
        if (event.key === "Escape") {{
          closeModal();
        }}
      }});
    }});
  </script>
  <style>
    :root {{
      --bg: #f5f1e8;
      --paper: #fffdf8;
      --ink: #1d1a16;
      --muted: #6c6257;
      --line: #d8cbb8;
      --accent: #9c5b2e;
      --accent-soft: #f3e0cf;
    }}
    * {{ box-sizing: border-box; }}
    body {{
      margin: 0;
      font-family: "Iowan Old Style", "Palatino Linotype", "Noto Serif SC", serif;
      color: var(--ink);
      background:
        radial-gradient(circle at top left, #efe2cf 0, transparent 32%),
        linear-gradient(180deg, #f7f2ea 0%, var(--bg) 100%);
    }}
    main {{
      max-width: 1180px;
      margin: 0 auto;
      padding: 32px 20px 64px;
    }}
    .hero {{
      background: var(--paper);
      border: 1px solid var(--line);
      border-radius: 24px;
      padding: 28px;
      box-shadow: 0 18px 48px rgba(68, 41, 17, 0.08);
    }}
    .eyebrow {{
      color: var(--accent);
      font-size: 13px;
      letter-spacing: 0.12em;
      text-transform: uppercase;
      margin-bottom: 8px;
    }}
    h1 {{ margin: 0 0 8px; font-size: clamp(32px, 5vw, 52px); }}
    .meta {{
      display: flex;
      gap: 12px;
      flex-wrap: wrap;
      color: var(--muted);
      margin: 14px 0 0;
    }}
    .chip {{
      border: 1px solid var(--line);
      border-radius: 999px;
      padding: 6px 12px;
      background: var(--accent-soft);
    }}
    .layout {{
      display: grid;
      grid-template-columns: 1.15fr 0.85fr;
      gap: 20px;
      margin-top: 20px;
    }}
    .panel {{
      background: var(--paper);
      border: 1px solid var(--line);
      border-radius: 24px;
      padding: 24px;
      box-shadow: 0 14px 36px rgba(68, 41, 17, 0.06);
    }}
    .panel h2 {{ margin-top: 0; font-size: 24px; }}
    .panel-head {{
      display: flex;
      justify-content: space-between;
      align-items: center;
      gap: 12px;
      margin-bottom: 16px;
    }}
    .panel-head h2 {{
      margin: 0;
    }}
    .cards {{
      display: grid;
      grid-template-columns: repeat(auto-fit, minmax(260px, 1fr));
      gap: 16px;
    }}
    .card {{
      border: 1px solid var(--line);
      border-radius: 18px;
      padding: 18px;
      background: #fffaf3;
    }}
    .card-head {{
      display: flex;
      justify-content: space-between;
      gap: 12px;
      align-items: baseline;
    }}
    .card h3 {{ margin: 0; font-size: 20px; }}
    .card code, .subtle code {{
      background: #f2e7d8;
      padding: 2px 8px;
      border-radius: 999px;
      font-size: 12px;
    }}
    .subsection h4 {{ margin-bottom: 8px; }}
    .card ul {{ margin: 0; padding-left: 18px; }}
    table {{
      width: 100%;
      border-collapse: collapse;
      font-size: 14px;
    }}
    th, td {{
      border-bottom: 1px solid var(--line);
      text-align: left;
      vertical-align: top;
      padding: 10px 8px;
    }}
    th {{ color: var(--muted); font-weight: 600; }}
    .mermaid-wrap {{
      overflow: auto;
      border: 1px dashed var(--line);
      border-radius: 18px;
      padding: 12px;
      background: #fffaf3;
    }}
    .mermaid {{
      min-width: max-content;
    }}
    .mermaid svg {{
      display: block;
      max-width: 100%;
      height: auto;
    }}
    .action-button {{
      border: 1px solid var(--line);
      background: var(--accent-soft);
      color: var(--ink);
      border-radius: 999px;
      padding: 8px 14px;
      font: inherit;
      cursor: pointer;
    }}
    .action-button:hover {{
      background: #edd3bc;
    }}
    .graph-modal {{
      border: none;
      padding: 0;
      width: min(96vw, 1400px);
      max-width: 96vw;
      background: transparent;
    }}
    .graph-modal::backdrop {{
      background: rgba(29, 26, 22, 0.58);
      backdrop-filter: blur(3px);
    }}
    .graph-modal-card {{
      background: var(--paper);
      border: 1px solid var(--line);
      border-radius: 24px;
      padding: 20px;
      box-shadow: 0 18px 48px rgba(68, 41, 17, 0.18);
    }}
    .graph-modal .mermaid-wrap {{
      max-height: 78vh;
    }}
    details {{
      margin-top: 20px;
      border-top: 1px solid var(--line);
      padding-top: 16px;
    }}
    pre {{
      white-space: pre-wrap;
      word-break: break-word;
      background: #1f1a16;
      color: #f7f0e7;
      padding: 16px;
      border-radius: 16px;
      overflow: auto;
    }}
    @media (max-width: 880px) {{
      .layout {{ grid-template-columns: 1fr; }}
      main {{ padding: 20px 14px 40px; }}
    }}
  </style>
</head>
<body>
  <main>
    <section class="hero">
      <div class="eyebrow">Top Ontology Review</div>
      <h1>{title}</h1>
      <p>{description}</p>
      <div class="meta">
        <span class="chip">Version: {version or "N/A"}</span>
        <span class="chip">Status: {status or "N/A"}</span>
      </div>
    </section>

    <section class="layout">
      <div class="panel">
        <h2>Top Classes</h2>
        <div class="cards">
          {render_class_cards(payload)}
        </div>
      </div>

      <div class="panel">
        <div class="panel-head">
          <h2>Ontology Graph</h2>
          <button id="open-graph-modal" class="action-button" type="button">Expand Graph</button>
        </div>
        <div class="mermaid-wrap" id="ontology-graph-inline">
          <div class="mermaid">{escape(mermaid_source)}</div>
        </div>
      </div>
    </section>

    <section class="panel">
      <h2>Relationship Categories</h2>
      <table>
        <thead>
          <tr>
            <th>Source</th>
            <th>Target</th>
            <th>Relation Types</th>
            <th>Description</th>
          </tr>
        </thead>
        <tbody>
          {render_relationship_rows(payload)}
        </tbody>
      </table>
    </section>

    <section class="panel subtle">
      <h2>Review Guidance</h2>
      <p>Please confirm that class boundaries are reasonable, relation categories are sufficient, relation directions are correct, and the schema can constrain downstream business ontology work.</p>
      <p>The authoritative structured artifact remains <code>ontology-work/outputs/top-ontology.json</code>. This page is only for human review.</p>
    </section>

    <details class="panel">
      <summary>View Embedded JSON</summary>
      <pre>{embedded_json}</pre>
    </details>
  </main>

  <dialog id="graph-modal" class="graph-modal">
    <div class="graph-modal-card">
      <div class="panel-head">
        <h2>Ontology Graph</h2>
        <button id="close-graph-modal" class="action-button" type="button">Close</button>
      </div>
      <div class="mermaid-wrap" id="ontology-graph-modal"></div>
    </div>
  </dialog>
</body>
</html>
"""


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Render top ontology JSON into a review HTML page."
    )
    parser.add_argument("--top", required=True, help="Top ontology JSON path.")
    parser.add_argument("--out", required=True, help="Output HTML file path.")
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    top_path = Path(args.top)
    out_path = Path(args.out)
    payload = load_json(top_path)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(render_html(payload), encoding="utf-8")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
