// In src/components/FinalOutputView.tsx
import React, { useMemo, useState } from 'react';
import type { FinalSummary, HistoryEntry, StepTone } from '../types';

interface FinalOutputViewProps {
  summary: FinalSummary;
  onAskAnother: () => void;
  onStartOver: () => void;
  onReview: () => void;
  history: HistoryEntry[];
  runDetails: {
    question: string;
    collection: string;
    timestamp: string | null;
  };
}

const toneStyles: Record<StepTone, { badge: string; panel: string; border: string }> = {
  blue: {
    badge: 'bg-blue-500/15 text-blue-100 border border-blue-400/50',
    panel: 'bg-blue-500/5',
    border: 'border-blue-400/40',
  },
  purple: {
    badge: 'bg-purple-500/15 text-purple-100 border border-purple-400/50',
    panel: 'bg-purple-500/5',
    border: 'border-purple-400/40',
  },
  green: {
    badge: 'bg-green-500/15 text-green-100 border border-green-400/50',
    panel: 'bg-green-500/5',
    border: 'border-green-400/40',
  },
  gray: {
    badge: 'bg-gray-500/15 text-gray-100 border border-gray-400/50',
    panel: 'bg-gray-500/5',
    border: 'border-gray-400/40',
  },
};

const STEP_LABELS: Record<number, { label: string; badge: string }> = {
  0: { label: 'Breakdown', badge: 'bg-blue-500/20 text-blue-100' },
  1: { label: 'Generation', badge: 'bg-purple-500/20 text-purple-100' },
  2: { label: 'Testing', badge: 'bg-green-500/20 text-green-100' },
};

const TYPE_BADGES: Record<string, string> = {
  MESSAGE: 'bg-nord-border/40 text-nord-frost',
  THINKING: 'bg-blue-500/20 text-blue-100',
  CHANGE: 'bg-yellow-500/20 text-yellow-100',
  USER_INPUT_REQUEST: 'bg-indigo-500/20 text-indigo-100',
  ERROR: 'bg-red-500/20 text-red-100',
};

const formatTimestamp = (isoDate: string | null) => {
  if (!isoDate) {
    return '—';
  }
  try {
    return new Date(isoDate).toLocaleString();
  } catch {
    return isoDate;
  }
};

export const FinalOutputView: React.FC<FinalOutputViewProps> = ({
  summary,
  onAskAnother,
  onStartOver,
  onReview,
  history,
  runDetails,
}) => {
  const recentHistory = useMemo(() => history.slice(-3).reverse(), [history]);
  const output = summary.output;
  const [historyOpen, setHistoryOpen] = useState(false);
  const [metadataOpen, setMetadataOpen] = useState(false);
  const [conversationOpen, setConversationOpen] = useState(false);

  const { codeBlock, metadata } = useMemo(() => {
    if (!output) {
      return { codeBlock: '', metadata: null as Record<string, unknown> | null };
    }

    // If the output is a JSON object with a "content" key, prefer that value.
    try {
      const parsed = typeof output === 'string' ? JSON.parse(output) : output;
      if (parsed && typeof parsed === 'object' && 'content' in parsed) {
        const { content, ...rest } = parsed as Record<string, unknown>;
        return {
          codeBlock: typeof content === 'string' ? content : JSON.stringify(content, null, 2),
          metadata: Object.keys(rest).length ? rest : null,
        };
      }
    } catch {
      // not JSON, fall back to raw string parsing below
    }

    if (typeof output === 'object') {
      return {
        codeBlock: JSON.stringify(output, null, 2),
        metadata: null,
      };
    }

    const normalized = output
      .replace(/\\n/g, '\n')
      .replace(/\\t/g, '    ')
      .replace(/\\"/g, '"');

    const trimmed = normalized.trim();
    if (!trimmed) {
      return { codeBlock: '', metadata: null };
    }

    const jsonStart = trimmed.lastIndexOf('\n{');
    if (jsonStart !== -1) {
      const jsonCandidate = trimmed.slice(jsonStart).trim();
      try {
        const parsed = JSON.parse(jsonCandidate);
        const code = trimmed.slice(0, jsonStart).trim();
        return { codeBlock: code, metadata: parsed };
      } catch {
        // ignore
      }
    }

    return { codeBlock: trimmed, metadata: null };
  }, [output]);

  const metadataPretty = useMemo(() => {
    if (!metadata) {
      return '';
    }
    try {
      return JSON.stringify(metadata, null, 2);
    } catch {
      return String(metadata);
    }
  }, [metadata]);

  const handleCopy = async () => {
    try {
      await navigator.clipboard.writeText(codeBlock || '');
    } catch (error) {
      console.warn('Failed to copy output', error);
    }
  };

  return (
    <div className="bg-nord-panel border border-nord-border rounded-lg shadow-nord grid md:grid-cols-3 gap-8 p-8">
      {/* --- Left Column (Description) --- */}
      <div className="md:col-span-1">
        <h3 className="text-lg font-semibold text-nord-frost">Process Complete</h3>
        <p className="mt-2 text-sm text-nord-snow leading-6">
          The generation task has finished. You can review the final output on the right.
        </p>

        <div className="mt-6 space-y-2 text-sm text-nord-snow">
          <div className="flex justify-between">
            <span className="text-nord-snow/70">Collection</span>
            <span className="font-medium text-nord-frost">{runDetails.collection || '—'}</span>
          </div>
          <div>
            <p className="text-nord-snow/70">Question</p>
            <p className="mt-1 whitespace-pre-wrap bg-nord-bg/70 border border-nord-border/60 rounded-md px-3 py-2 text-xs">
              {runDetails.question || 'No question provided.'}
            </p>
          </div>
          <div className="flex justify-between text-xs text-nord-snow/60">
            <span>Completed</span>
            <time>{formatTimestamp(runDetails.timestamp)}</time>
          </div>
        </div>

        {/* --- Action Buttons --- */}
        <div className="mt-8 space-y-3">
          <button
            onClick={onReview}
            className="w-full text-center px-4 py-2 text-sm font-semibold text-nord-bg bg-gradient-to-r from-nord-frost/95 via-white to-nord-aurora-green/60 rounded-md hover:opacity-95 transition-all shadow-sm shadow-nord-aurora-green/30"
          >
            Review &amp; Edit Question
          </button>
          <button
            onClick={onAskAnother}
            className="w-full text-center px-4 py-2 text-sm font-semibold text-nord-bg bg-gradient-to-r from-nord-frost/95 via-white to-nord-aurora-blue/60 rounded-md hover:opacity-95 transition-all shadow-sm shadow-nord-aurora-blue/30"
          >
            Ask Another Question
          </button>
          <button
            onClick={onStartOver}
            className="w-full text-center px-4 py-2 text-sm font-semibold text-nord-bg bg-gradient-to-r from-nord-frost/95 via-white to-nord-aurora-purple/60 rounded-md hover:opacity-95 transition-all shadow-sm shadow-nord-aurora-purple/30"
          >
            Start Over
          </button>
          {summary.conversation && summary.conversation.length > 0 && (
            <button
              onClick={() => setConversationOpen((prev) => !prev)}
              className="w-full text-center px-4 py-2 text-xs font-semibold text-nord-frost bg-nord-bg/70 border border-nord-border/60 rounded-md hover:bg-nord-bg transition-colors"
            >
              {conversationOpen ? 'Hide Conversation Log' : `View Conversation Log (${summary.conversation.length})`}
            </button>
          )}
        </div>

        {recentHistory.length > 0 && (
          <div className="mt-10">
            <button
              onClick={() => setHistoryOpen((prev) => !prev)}
              className="w-full flex items-center justify-between bg-nord-bg/70 border border-nord-border/60 rounded-md px-3 py-2 text-xs font-semibold text-nord-snow/90 hover:bg-nord-bg transition-colors"
            >
              <span>Recent History</span>
              <span className="text-nord-snow/60">{historyOpen ? 'Hide' : 'Show'}</span>
            </button>
            {historyOpen && (
              <ul className="mt-3 space-y-3 text-xs text-nord-snow">
                {recentHistory.map((entry) => (
                  <li key={entry.id} className="bg-nord-bg/60 border border-nord-border/50 rounded-md p-3">
                    <div className="flex justify-between mb-1">
                      <span className="font-medium text-nord-frost/90">{entry.collection || '—'}</span>
                      <time className="text-nord-snow/60">{formatTimestamp(entry.timestamp)}</time>
                    </div>
                    <p className="text-nord-snow/70">{entry.question.slice(0, 120)}{entry.question.length > 120 ? '…' : ''}</p>
                  </li>
                ))}
              </ul>
            )}
          </div>
        )}
      </div>

      {/* --- Right Column (Final Output) --- */}
      <div className="md:col-span-2">
        <div className="space-y-4">
          {summary.steps.map((step) => {
            if (!step.message) {
              return null;
            }
            const styles = toneStyles[step.tone] || toneStyles.gray;
            return (
              <section
                key={step.id}
                className={`rounded-lg border ${styles.border} ${styles.panel} p-4 shadow-sm space-y-3`}
              >
                <header className="flex items-center justify-between gap-3">
                  <span className={`px-3 py-1 text-xs font-semibold rounded-full ${styles.badge}`}>
                    {step.label}
                  </span>
                  <span className="text-xs text-nord-snow/60">Latest output</span>
                </header>
                <pre className="text-xs md:text-sm text-nord-snow whitespace-pre-wrap leading-relaxed font-sans">
                  {step.message}
                </pre>
              </section>
            );
          })}
        </div>

        <div className="flex items-center justify-between mb-2 mt-6">
          <label className="block text-sm font-medium text-nord-snow">Final Output</label>
          <button
            onClick={handleCopy}
            className="text-xs font-semibold text-nord-bg bg-nord-frost px-3 py-1 rounded-md hover:bg-nord-frost/80 transition-colors"
          >
            Copy
          </button>
        </div>
        {codeBlock ? (
          <pre className="h-[45vh] bg-gradient-to-br from-nord-frost/10 via-nord-bg to-nord-bg p-5 rounded-lg overflow-y-auto text-nord-frost text-xs md:text-sm whitespace-pre leading-relaxed font-mono border border-nord-frost/40 shadow-inner">
            {codeBlock}
          </pre>
        ) : (
          <p className="text-sm text-nord-snow/70 bg-nord-bg p-4 rounded-md border border-nord-border/70">No output was generated.</p>
        )}
        {summary.artifacts && summary.artifacts.length > 0 && (
          <div className="mt-6 space-y-4">
            <h4 className="text-sm font-semibold text-nord-snow/90">Generated Visuals</h4>
            <div className="grid gap-4 sm:grid-cols-2">
              {summary.artifacts.map((artifact) => {
                const dataUrl = `data:${artifact.media_type};base64,${artifact.data}`;
                return (
                  <figure key={artifact.name} className="bg-nord-bg rounded-md border border-nord-border/60 p-3 shadow-sm">
                    {!artifact.error ? (
                      <img src={dataUrl} alt={artifact.name} className="w-full h-auto rounded" />
                    ) : (
                      <p className="text-xs text-nord-snow/70">Unable to display artifact {artifact.name}</p>
                    )}
                    <figcaption className="mt-2 text-xs text-nord-snow/60 truncate" title={artifact.name}>
                      {artifact.name}
                    </figcaption>
                  </figure>
                );
              })}
            </div>
          </div>
        )}
        {summary.conversation && summary.conversation.length > 0 && conversationOpen && (
          <div className="mt-6">
            <h4 className="text-sm font-semibold text-nord-snow/90 mb-2">Conversation Log</h4>
            <div className="max-h-64 overflow-y-auto space-y-3 bg-nord-bg/70 border border-nord-border/60 p-3 rounded-md">
              {summary.conversation.map((entry, idx) => {
                const stepInfo = STEP_LABELS[entry.id] || { label: 'System', badge: 'bg-gray-500/20 text-gray-100' };
                const typeBadge = TYPE_BADGES[entry.type] || TYPE_BADGES.MESSAGE;
                return (
                  <article key={`${entry.timestamp}-${idx}`} className="space-y-2">
                    <header className="flex flex-wrap items-center gap-2 text-xs">
                      <span className={`px-2 py-0.5 rounded-full font-semibold ${stepInfo.badge}`}>{stepInfo.label}</span>
                      <span className={`px-2 py-0.5 rounded-full font-medium ${typeBadge}`}>{entry.type}</span>
                      <span className="text-nord-snow/60">{entry.timestamp}</span>
                    </header>
                    <pre className="bg-nord-bg p-2 rounded text-[11px] text-nord-snow whitespace-pre-wrap leading-relaxed border border-nord-border/50">
                      {entry.message}
                    </pre>
                  </article>
                );
              })}
            </div>
          </div>
        )}
        {metadataPretty && (
          <div className="mt-4">
            <button
              onClick={() => setMetadataOpen((prev) => !prev)}
              className="text-xs font-semibold text-nord-bg bg-nord-frost px-3 py-1 rounded-md hover:bg-nord-frost/80 transition-colors"
            >
              {metadataOpen ? 'Hide Metadata' : 'Show Metadata'}
            </button>
            {metadataOpen && (
              <pre className="mt-3 bg-nord-bg p-4 rounded-md overflow-x-auto text-xs text-nord-frost whitespace-pre font-mono border border-nord-border/60">
                {metadataPretty}
              </pre>
            )}
          </div>
        )}
      </div>
    </div>
  );
};
