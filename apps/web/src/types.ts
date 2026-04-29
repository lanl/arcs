// src/types.ts
import type { ReactNode } from "react";

export type WsType = "MESSAGE" | "THINKING" | "CHANGE" | "USER_INPUT_REQUEST";

export interface ChatHistoryProps {
  inputs: string;
  output: string;
  history_id: number;
}

export interface Artifact {
  name: string;
  media_type: string;
  data: string;
  error?: boolean;
}

export interface Message {
  input: string;
  id: number;                 // zero-based index for outputs/streams
  iterations?: number;
  time?: number;
  tokens_generated?: number;
  history?: string;
  title?: string;
  durationMs?: number;        // for action bar countdown on MESSAGE
  artifacts?: Artifact[];
}

export type socketMessage =
  | { type: "MESSAGE"; payload: Message; timestamp: number }
  | { type: "THINKING"; payload: Message; timestamp: number }
  | { type: "CHANGE"; payload: Message; timestamp: number };

export interface InteractionBoxProps {
  stepName: string;
  output: MessageFormat[];                     
  streamText?: MessageFormat[];                           
  onInputSumission: (input: string, id: number) => Promise<void>;
  userInputOn: boolean;
  id: number;

  asPopOut?: boolean;
  open?: boolean;
  onOpenChange?: (next: boolean) => void;
  info?: ReactNode;
  liveSinceTs?: number | null;                 
}

export interface OptionBarProps{
  config: Config;
  handleConfigChange: (input: Config) => void | Promise<void>;
}

export type SystemSize = "small" | "medium" | "large";

export type DownloadType = "folder" | "req" | "meta"

export interface Config {
  library: string;
  collection: string;
  reqs: string;
  userTimeout: number;
  reiterations: number;
  toggled: boolean[];
  startMessage: string;
  system: SystemSize;
  uploadedFiles?: string[];      
  save:boolean               
}


export type MessageFormat = {
  type:string,
  message: string,
}

export interface HistoryEntry {
  id: string;
  question: string;
  response: string;
  collection: string;
  timestamp: string;
  conversation?: ProcessLogMessage[];
}

export interface ProcessLogMessage {
  id: number;
  type: string;
  message: string;
  timestamp: string;
  history?: string[] | string;
}

export type StepTone = "blue" | "purple" | "green" | "gray";

export interface StepSummary {
  id: number;
  label: string;
  tone: StepTone;
  message: string;
}

export interface FinalSummary {
  output: string;
  steps: StepSummary[];
  rawHistory?: string | string[];
  metadata?: Record<string, unknown> | null;
  artifacts?: Artifact[];
  conversation?: ProcessLogMessage[];
}
