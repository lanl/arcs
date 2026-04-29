import React, { useState, useEffect, useRef } from 'react';
import type { FinalSummary, ProcessLogMessage, StepSummary, StepTone } from '../types';

interface ProcessViewProps {
  onProcessComplete: (summary: FinalSummary) => void;
}

const STEP_INFO: Record<number, { name: string; color: string; tone: StepTone }> = {
  0: { name: 'Breakdown', color: 'bg-blue-400', tone: 'blue' },
  1: { name: 'Generation', color: 'bg-purple-500', tone: 'purple' },
  2: { name: 'Testing', color: 'bg-green-500', tone: 'green' },
};

const LogEntry = ({ id, type, message, timestamp }: ProcessLogMessage) => {
  // Fallback for system messages or unknown IDs.
  const { name, color } = STEP_INFO[id] || { name: 'System', color: 'bg-gray-500', tone: 'gray' };

  // Special styling for message types.
  let messageStyle = 'text-gray-200';
  if (type === 'CHANGE') {
    messageStyle = 'text-yellow-300 italic';
  } else if (type === 'USER_INPUT_REQUEST') {
    messageStyle = 'text-blue-300 font-semibold';
  }

  return (
    <div className="flex gap-4 font-mono text-sm mb-2">
      <span className="text-gray-400 whitespace-nowrap">[{timestamp}]</span>
      <span className={`px-2 py-0.5 text-xs rounded-full font-bold text-white ${color}`}>{name}</span>
      <p className={`whitespace-pre-wrap ${messageStyle}`}>{message}</p>
    </div>
  );
};

export const ProcessView: React.FC<ProcessViewProps> = ({ onProcessComplete }) => {
  const [messages, setMessages] = useState<ProcessLogMessage[]>([]);
  const [input, setInput] = useState('');
  const [lastMessageId, setLastMessageId] = useState<number>(0);
  const logContainerRef = useRef<HTMLDivElement>(null);
  const socketRef = useRef<WebSocket | null>(null);
  const [inputPrompt, setInputPrompt] = useState<{ id: number; message: string } | null>(null);

  const stringifyValue = (value: unknown): string => {
    if (value === null || value === undefined) {
      return '';
    }
    if (typeof value === 'string') {
      return value;
    }
    if (typeof value === 'number' || typeof value === 'boolean') {
      return String(value);
    }
    if (Array.isArray(value)) {
      return value
        .map((item) => stringifyValue(item))
        .filter((item) => item !== '')
        .join('\n\n');
    }
    try {
      return JSON.stringify(value, null, 2);
    } catch (error) {
      console.warn('Failed to stringify value', value, error);
      return String(value);
    }
  };

  useEffect(() => {
    // Establish WebSocket connection.
    const ws = new WebSocket('ws://localhost:8000/ws');
    socketRef.current = ws;

    ws.onopen = () => console.log("WebSocket connected!");

    ws.onmessage = (event) => {
      try {
        const raw = JSON.parse(event.data);
        const { type, payload } = raw;

        if (!payload) {
          throw new Error('Missing payload');
        }

        if (type === 'PROCESS_COMPLETE') {
          let outputValue: unknown = payload.input;
          if (payload && typeof payload === 'object' && 'message' in payload) {
            outputValue = payload.message;
          }
          const output = stringifyValue(outputValue);
          const stepSummaries: StepSummary[] = Object.entries(STEP_INFO).map(([key, info]) => {
            const nodeId = Number(key);
            const nodeMessage = [...messages]
              .reverse()
              .find((msg) => msg.id === nodeId && msg.type !== 'THINKING' && msg.type !== 'USER_INPUT_REQUEST')
              ?.message ?? '';
            return {
              id: nodeId,
              label: info.name,
              tone: info.tone,
              message: nodeMessage,
            };
          });

          const summary: FinalSummary = {
            output,
            steps: stepSummaries,
            rawHistory: payload.history,
            metadata: payload.metadata ?? null,
            artifacts: payload.artifacts ?? [],
            conversation: messages.slice(),
          };

          onProcessComplete(summary);
          ws.close();
          return;
        }

        const messageText = stringifyValue(payload.input ?? payload);

        if (type === 'USER_INPUT_REQUEST') {
          setInputPrompt({
            id: typeof payload.id === 'number' ? payload.id : lastMessageId,
            message: messageText || 'Input requested.',
          });
        }

        const entryId = typeof payload.id === 'number' ? payload.id : lastMessageId;

        const newLogEntry: ProcessLogMessage = {
          id: entryId,
          type: type || 'MESSAGE',
          message: messageText,
          history: payload.history,
          timestamp: new Date().toLocaleTimeString(),
        };

        setMessages(prev => [...prev, newLogEntry]);
        setLastMessageId(entryId);
      } catch (error) {
        console.error('Error parsing WebSocket message:', event.data, error);
        const errorLog: ProcessLogMessage = {
          id: -1,
          type: 'ERROR',
          message: 'Received a malformed message from server.',
          timestamp: new Date().toLocaleTimeString(),
        };
        setMessages(prev => [...prev, errorLog]);
      }
    };

    ws.onclose = () => console.log("WebSocket disconnected.");
    ws.onerror = (err) => console.error("WebSocket error:", err);

    // Cleanup on component unmount.
    return () => {
      if (ws.readyState === WebSocket.OPEN) {
        ws.close();
      }
    };
  }, [onProcessComplete]);

  // Auto-scroll to the bottom of the log container when new messages arrive.
  useEffect(() => {
    if (logContainerRef.current) {
        logContainerRef.current.scrollTop = logContainerRef.current.scrollHeight;
    }
  }, [messages]);

  // Automatically clear the user input prompt after 10 seconds of inactivity.
  useEffect(() => {
    if (!inputPrompt) {
      return;
    }
    const timeout = setTimeout(() => {
      setInputPrompt((current) => (current === inputPrompt ? null : current));
    }, 10000);
    return () => clearTimeout(timeout);
  }, [inputPrompt]);

  const handleSendMessage = () => {
    if (input.trim() === '' || !socketRef.current || socketRef.current.readyState !== WebSocket.OPEN) return;
    
    // Structure the message to be sent to the backend.
    const messageToSend = {
      type: 'MESSAGE',
      payload: { input: input, id: inputPrompt?.id ?? lastMessageId },
      timestamp: Date.now(),
    };

    socketRef.current.send(JSON.stringify(messageToSend));
    setInput('');
    setInputPrompt(null);
  };

  return (
    <div className="bg-gray-800 border border-gray-700 rounded-lg shadow-lg p-6 font-sans">
      {inputPrompt && (
        <div className="mb-4 rounded-lg border border-blue-500/60 bg-blue-500/10 px-4 py-3 text-sm text-blue-100 shadow-sm">
          <p className="font-semibold text-blue-200">{STEP_INFO[inputPrompt.id]?.name || 'Process'} needs your feedback.</p>
          <p className="mt-1 text-blue-100/90">{inputPrompt.message}</p>
          <p className="mt-2 text-xs text-blue-200/70">Respond using the input box below to keep things moving.</p>
        </div>
      )}
      <div className="flex justify-between items-center mb-4">
        <h3 className="text-lg font-semibold text-white">Live Process Log</h3>
        <span className="text-sm text-blue-400 font-medium flex items-center gap-2">
            <span className="relative flex h-3 w-3">
                <span className="animate-ping absolute inline-flex h-full w-full rounded-full bg-blue-400 opacity-75"></span>
                <span className="relative inline-flex rounded-full h-3 w-3 bg-blue-400"></span>
            </span>
            Running
        </span>
      </div>
      <div ref={logContainerRef} className="h-[60vh] bg-gray-900 p-4 rounded-md overflow-y-auto mb-4 border border-gray-700">
        {messages.length === 0 && <p className="text-gray-400 italic">Connecting to server and waiting for messages...</p>}
        {messages.map((msg, index) => (<LogEntry key={index} {...msg} />))}
      </div>
      <div className="flex gap-4">
        <input 
            type="text" 
            value={input} 
            onChange={(e) => setInput(e.target.value)} 
            onKeyDown={(e) => e.key === 'Enter' && handleSendMessage()} 
            placeholder="Send feedback to the running process..." 
            className="w-full bg-gray-900 border border-gray-700 rounded-md px-3 py-2 text-white focus:outline-none focus:border-blue-500 focus:ring-2 focus:ring-blue-500/50" 
        />
        <button 
            onClick={handleSendMessage} 
            className="px-4 py-2 text-sm font-medium text-white bg-blue-600 rounded-md hover:bg-blue-700 transition-colors shadow-md disabled:opacity-50 disabled:cursor-not-allowed"
            disabled={!socketRef.current || socketRef.current.readyState !== WebSocket.OPEN}
        >
            Send
        </button>
      </div>
    </div>
  );
};
