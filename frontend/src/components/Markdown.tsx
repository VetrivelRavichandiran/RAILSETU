"use client";

import React from "react";

/**
 * Small Markdown renderer for assistant answers.
 *
 * Supports headings, bold, italic, inline code, fenced code blocks, lists,
 * blockquotes, tables and links. Everything is rendered as React elements, so
 * untrusted model text is never inserted as HTML.
 */

function renderInline(text: string, keyPrefix: string): React.ReactNode[] {
  const pattern =
    /(\*\*[^*]+\*\*|__[^_]+__|`[^`]+`|\*[^*\n]+\*|\[[^\]]+\]\([^)\s]+\))/g;
  const parts = text.split(pattern);
  return parts.filter(Boolean).map((part, index) => {
    const key = `${keyPrefix}-${index}`;
    if (part.startsWith("**") && part.endsWith("**")) {
      return <strong key={key} className="font-semibold text-white">{part.slice(2, -2)}</strong>;
    }
    if (part.startsWith("__") && part.endsWith("__")) {
      return <strong key={key} className="font-semibold text-white">{part.slice(2, -2)}</strong>;
    }
    if (part.startsWith("`") && part.endsWith("`")) {
      return (
        <code key={key} className="rounded bg-midnight-950 px-1.5 py-0.5 font-mono text-[0.8em] text-cyan-300">
          {part.slice(1, -1)}
        </code>
      );
    }
    if (part.startsWith("*") && part.endsWith("*") && part.length > 2) {
      return <em key={key}>{part.slice(1, -1)}</em>;
    }
    const link = /^\[([^\]]+)\]\(([^)\s]+)\)$/.exec(part);
    if (link) {
      const [, label, href] = link;
      const safe = /^https?:\/\//i.test(href);
      if (safe) {
        return (
          <a
            key={key}
            href={href}
            target="_blank"
            rel="noopener noreferrer"
            className="text-cyan-300 underline decoration-cyan-500/40 hover:text-cyan-200"
          >
            {label}
          </a>
        );
      }
      return <span key={key}>{label}</span>;
    }
    return <React.Fragment key={key}>{part}</React.Fragment>;
  });
}

function splitRow(line: string): string[] {
  return line
    .trim()
    .replace(/^\|/, "")
    .replace(/\|$/, "")
    .split("|")
    .map((cell) => cell.trim());
}

export default function Markdown({ content }: { content: string }) {
  const lines = (content || "").replace(/\r\n/g, "\n").split("\n");
  const blocks: React.ReactNode[] = [];
  let index = 0;
  let blockKey = 0;

  const nextKey = () => `md-${blockKey++}`;

  while (index < lines.length) {
    const line = lines[index];

    // Fenced code block
    if (line.trimStart().startsWith("```")) {
      const language = line.trim().slice(3).trim();
      const body: string[] = [];
      index += 1;
      while (index < lines.length && !lines[index].trimStart().startsWith("```")) {
        body.push(lines[index]);
        index += 1;
      }
      index += 1;
      blocks.push(
        <div key={nextKey()} className="my-3 overflow-hidden rounded-lg border border-midnight-600 bg-midnight-950">
          {language && (
            <div className="border-b border-midnight-600 px-3 py-1 font-mono text-[10px] uppercase tracking-wider text-slate-500">
              {language}
            </div>
          )}
          <pre className="overflow-x-auto px-3 py-2.5 text-xs leading-relaxed">
            <code className="font-mono text-slate-200">{body.join("\n")}</code>
          </pre>
        </div>
      );
      continue;
    }

    // Blank line
    if (!line.trim()) {
      index += 1;
      continue;
    }

    // Heading
    const heading = /^(#{1,4})\s+(.*)$/.exec(line.trim());
    if (heading) {
      const level = heading[1].length;
      const text = heading[2];
      const classes =
        level <= 2
          ? "mt-4 mb-2 font-display text-base font-semibold text-white"
          : "mt-3 mb-1.5 font-display text-sm font-semibold text-white";
      blocks.push(
        <div key={nextKey()} className={classes}>
          {renderInline(text, nextKey())}
        </div>
      );
      index += 1;
      continue;
    }

    // Table
    if (
      line.includes("|") &&
      index + 1 < lines.length &&
      /^\s*\|?[\s:-]+\|[\s:|-]*$/.test(lines[index + 1])
    ) {
      const header = splitRow(line);
      index += 2;
      const rows: string[][] = [];
      while (index < lines.length && lines[index].includes("|")) {
        rows.push(splitRow(lines[index]));
        index += 1;
      }
      blocks.push(
        <div key={nextKey()} className="my-3 overflow-x-auto rounded-lg border border-midnight-600">
          <table className="min-w-full border-collapse text-left text-xs">
            <thead className="bg-midnight-800/80">
              <tr>
                {header.map((cell, cellIndex) => (
                  <th key={cellIndex} className="border-b border-midnight-600 px-3 py-2 font-semibold text-slate-200">
                    {renderInline(cell, `th-${cellIndex}`)}
                  </th>
                ))}
              </tr>
            </thead>
            <tbody>
              {rows.map((row, rowIndex) => (
                <tr key={rowIndex} className="odd:bg-midnight-900/40">
                  {header.map((_, cellIndex) => (
                    <td key={cellIndex} className="border-b border-midnight-700/60 px-3 py-2 text-slate-300">
                      {renderInline(row[cellIndex] ?? "", `td-${rowIndex}-${cellIndex}`)}
                    </td>
                  ))}
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      );
      continue;
    }

    // Lists
    if (/^\s*([-*•]|\d+\.)\s+/.test(line)) {
      const ordered = /^\s*\d+\.\s+/.test(line);
      const items: string[] = [];
      while (index < lines.length && /^\s*([-*•]|\d+\.)\s+/.test(lines[index])) {
        items.push(lines[index].replace(/^\s*([-*•]|\d+\.)\s+/, ""));
        index += 1;
      }
      const ListTag = ordered ? "ol" : "ul";
      blocks.push(
        <ListTag
          key={nextKey()}
          className={`my-2 space-y-1 pl-5 text-sm text-slate-200 ${
            ordered ? "list-decimal" : "list-disc"
          }`}
        >
          {items.map((item, itemIndex) => (
            <li key={itemIndex} className="leading-relaxed">
              {renderInline(item, `li-${itemIndex}`)}
            </li>
          ))}
        </ListTag>
      );
      continue;
    }

    // Blockquote
    if (line.trimStart().startsWith(">")) {
      const body: string[] = [];
      while (index < lines.length && lines[index].trimStart().startsWith(">")) {
        body.push(lines[index].trimStart().replace(/^>\s?/, ""));
        index += 1;
      }
      blocks.push(
        <blockquote
          key={nextKey()}
          className="my-2 border-l-2 border-cyan-500/50 pl-3 text-sm italic text-slate-300"
        >
          {renderInline(body.join(" "), nextKey())}
        </blockquote>
      );
      continue;
    }

    // Paragraph
    const paragraph: string[] = [];
    while (
      index < lines.length &&
      lines[index].trim() &&
      !/^\s*([-*•]|\d+\.)\s+/.test(lines[index]) &&
      !lines[index].trimStart().startsWith("```") &&
      !/^(#{1,4})\s+/.test(lines[index].trim()) &&
      !lines[index].trimStart().startsWith(">")
    ) {
      paragraph.push(lines[index]);
      index += 1;
    }
    blocks.push(
      <p key={nextKey()} className="my-1.5 text-sm leading-relaxed text-slate-200">
        {renderInline(paragraph.join(" "), nextKey())}
      </p>
    );
  }

  return <div className="markdown">{blocks}</div>;
}
