import React from 'react';
import type { HistoryEntry } from '../types';

interface HistoryPanelProps {
  history: HistoryEntry[];
}

const formatTimestamp = (isoDate: string) => {
  try {
    return new Date(isoDate).toLocaleString();
  } catch {
    return isoDate;
  }
};

const decodeText = (text: string) =>
  text
    .replace(/\\n/g, '\n')
    .replace(/\\t/g, '    ')
    .replace(/\\"/g, '"');

const STEP_LABELS: Record<number, string> = {
  0: 'Breakdown',
  1: 'Generation',
  2: 'Testing',
};

export const HistoryPanel: React.FC<HistoryPanelProps> = ({ history }) => {
  return (
    <section className="bg-nord-panel border border-nord-border rounded-lg shadow-nord p-6">
      <header className="flex items-center justify-between mb-4">
        <h3 className="text-lg font-semibold text-nord-frost">Saved History</h3>
        <span className="text-xs text-nord-snow/70">Stored locally on this device</span>
      </header>

      {history.length === 0 ? (
        <p className="text-sm text-nord-snow/80">No saved runs yet. Complete a process to see it here.</p>
      ) : (
        <ul className="space-y-4">
          {history
            .slice()
            .reverse()
            .map((entry) => (
              <li key={entry.id} className="border border-nord-border/60 rounded-md p-4 bg-nord-bg/60">
                <div className="flex flex-wrap items-center justify-between gap-2 mb-3">
                  <span className="text-sm font-medium text-nord-frost">{entry.collection || 'Unknown collection'}</span>
                  <time className="text-xs text-nord-snow/60">{formatTimestamp(entry.timestamp)}</time>
                </div>
                <div className="space-y-2 text-sm text-nord-snow">
                  <div>
                    <p className="text-nord-snow/70 text-xs uppercase tracking-wide">Question</p>
                    <p className="whitespace-pre-wrap mt-1">{entry.question || '—'}</p>
                  </div>
                  <details className="bg-nord-bg/80 border border-nord-border/60 rounded-md">
                    <summary className="cursor-pointer select-none px-3 py-2 text-xs text-nord-frost/80">View Response</summary>
                    <pre className="px-3 py-3 text-xs text-nord-snow whitespace-pre-wrap overflow-x-auto">{decodeText(entry.response)}</pre>
                  </details>
                  {entry.conversation && entry.conversation.length > 0 && (
                    <details className="bg-nord-bg/80 border border-nord-border/60 rounded-md">
                      <summary className="cursor-pointer select-none px-3 py-2 text-xs text-nord-frost/80">Conversation</summary>
                      <div className="px-3 py-3 space-y-3 text-xs text-nord-snow">
                        {entry.conversation.map((log, idx) => (
                          <div key={`${log.timestamp}-${idx}`} className="border border-nord-border/40 rounded-md p-2">
                            <div className="flex flex-wrap items-center gap-2 mb-2 text-[11px] text-nord-snow/70">
                              <span className="font-semibold text-nord-frost">{STEP_LABELS[log.id] || 'System'}</span>
                              <span>{log.type}</span>
                              <span>{log.timestamp}</span>
                            </div>
                            <pre className="whitespace-pre-wrap text-[11px] text-nord-snow/80">{log.message}</pre>
                          </div>
                        ))}
                      </div>
                    </details>
                  )}
                </div>
              </li>
            ))}
        </ul>
      )}
    </section>
  );
};
