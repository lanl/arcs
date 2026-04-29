import React , { useEffect, useMemo, useState } from "react";

// Import the new components
import { Stepper } from "./components/Stepper";
import { Step1_DataSource } from "./components/Data";
import { Step2_Behavior } from "./components/Behavior";
import { Step3_Question } from "./components/Question";
import { Step4_Review } from "./components/Run";
import { ProcessView } from './components/ProcessView';
import { FinalOutputView } from "./components/FinalView";
import { HistoryPanel } from "./components/HistoryPanel";
import type { FinalSummary, HistoryEntry } from "./types";

export interface Behavior {
  userTimeout: number;
  reiterations: number;
  system: string;
  toggled: boolean[];
  save: boolean;
}

export interface Data {
    collection: string;
    reqs: string;
    fileUpload: boolean;
}


export interface AppConfig {
  dataSource: Data
  behavior: Behavior
  startMessage: string;
  library: string; // Keep all fields to match backend model
}

// Corrected initial configuration with the 'behavior' object properly nested
const initialConfig: AppConfig = {
  dataSource: {
    collection: '',
    reqs: '',
    fileUpload: false,
  },
  behavior: {
    userTimeout: 10000,
    reiterations: 3,
    system: 'large',
    toggled: [true, true, true],
    save: false,
  },
  startMessage: '',
  library: 'default-library',
};

function App() {
  const [currentStep, setCurrentStep] = useState(1);
  const [view, setView] = useState<'config' | 'running' | 'finished'>('config');
  const [config, setConfig] = useState<AppConfig>(initialConfig);
  const [finalSummary, setFinalSummary] = useState<FinalSummary | null>(null);
  const [lastRunConfig, setLastRunConfig] = useState<AppConfig | null>(null);
  const [lastRunTimestamp, setLastRunTimestamp] = useState<string | null>(null);
  const [historyOpen, setHistoryOpen] = useState(false);
  const [history, setHistory] = useState<HistoryEntry[]>(() => {
    if (typeof window === 'undefined') {
      return [];
    }
    try {
      const stored = window.localStorage.getItem('arcs-history');
      return stored ? JSON.parse(stored) : [];
    } catch (error) {
      console.warn('Unable to load history from localStorage', error);
      return [];
    }
  });

  useEffect(() => {
    if (typeof window === 'undefined') {
      return;
    }
    try {
      window.localStorage.setItem('arcs-history', JSON.stringify(history));
    } catch (error) {
      console.warn('Unable to persist history to localStorage', error);
    }
  }, [history]);

  const handleConfigChange = (newConfig: Partial<AppConfig>) => {
    setConfig(prev => ({
      ...prev,
      ...newConfig,
      dataSource: { ...prev.dataSource, ...newConfig.dataSource },
      behavior: { ...prev.behavior, ...newConfig.behavior },
    }));
  };

  const handleNext = () => setCurrentStep((prev) => Math.min(prev + 1, 4));
  const handlePrevious = () => setCurrentStep((prev) => Math.max(prev - 1, 1));

  const handleStartProcess = async () => {
    const snapshot: AppConfig = {
      ...config,
      dataSource: { ...config.dataSource },
      behavior: { ...config.behavior },
    };
    setLastRunConfig(snapshot);
    setFinalSummary(null);
    const flatConfig = {
      ...config,
      ...config.dataSource,
      ...config.behavior
    };

    
    try {
      const response = await fetch('http://localhost:8000/api/start', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(flatConfig),
      });
      if (!response.ok) throw new Error('Failed to start process');
      setView('running');
    } catch (error) {
      console.error("Error starting process:", error);
      alert("Could not start the process. See console for details.");
    }
  };

  const handleProcessComplete = (summary: FinalSummary) => {
    setFinalSummary(summary);
    const timestamp = new Date().toISOString();
    setLastRunTimestamp(timestamp);
    const runConfig = lastRunConfig ?? {
      ...config,
      dataSource: { ...config.dataSource },
      behavior: { ...config.behavior },
    };
    const historyEntry: HistoryEntry = {
      id: `${timestamp}-${Math.random().toString(16).slice(2)}`,
      question: runConfig.startMessage,
      response: summary.output,
      collection: runConfig.dataSource.collection,
      timestamp,
      conversation: summary.conversation,
    };
    setHistory((prev) => [...prev, historyEntry]);
    setView('finished');
  };

  const handleStartOver = () => {
    setConfig(initialConfig);
    setFinalSummary(null);
    setView('config');
    setCurrentStep(1);
  };
  const handleAskAgain = () => {
    setFinalSummary(null);
    setView('config');
    setCurrentStep(3);
  };

  const handleReturnToReview = () => {
    setView('config');
    setCurrentStep(4);
  };

  const lastRunDetails = useMemo(() => {
    if (!lastRunConfig) {
      return {
        question: config.startMessage,
        collection: config.dataSource.collection,
        timestamp: lastRunTimestamp,
      };
    }
    return {
      question: lastRunConfig.startMessage,
      collection: lastRunConfig.dataSource.collection,
      timestamp: lastRunTimestamp,
    };
  }, [config.dataSource.collection, config.startMessage, lastRunConfig, lastRunTimestamp]);


  const renderCurrentStep = () => {
    switch (currentStep) {
      case 1: return <Step1_DataSource config={config} onConfigChange={handleConfigChange} />;
      case 2: 
      if(config.dataSource.collection === "" || !config.dataSource.fileUpload){
        setCurrentStep(1)
        alert("You must have a collection name and uploaded a file")
        return <Step1_DataSource config={config} onConfigChange={handleConfigChange} />
      }
      return <Step2_Behavior config={config} onConfigChange={handleConfigChange} />;
      case 3: return <Step3_Question config={config} onConfigChange={handleConfigChange} />;
      case 4: return <Step4_Review config={config} />;
      default: return <Step1_DataSource config={config} onConfigChange={handleConfigChange} />;
    }
  };

  return (
    <div className="bg-nord-bg text-nord-frost min-h-screen font-sans">
      <div className="max-w-5xl mx-auto p-8">
        <div className="text-center mb-12">
          <h1 className="text-4xl font-bold font-heading text-nord-frost">Code Generation Process</h1>
          <p className="mt-2 text-nord-snow">Follow the steps below to configure and run the generation task.</p>
        </div>
        {view === 'config' && (
          <>
            <Stepper currentStep={currentStep} totalSteps={4} onNext={handleNext} onPrevious={handlePrevious} onRun={handleStartProcess} />
            <main className="mt-8">{renderCurrentStep()}</main>
            <div className="mt-10">
              <button
                onClick={() => setHistoryOpen((prev) => !prev)}
                className="w-full flex items-center justify-between bg-nord-panel/70 border border-nord-border/70 rounded-md px-4 py-3 text-sm font-medium text-nord-snow hover:bg-nord-panel transition-colors shadow"
              >
                <span>Past Runs</span>
                <span className="text-xs text-nord-snow/70">{historyOpen ? 'Hide' : 'Show'}</span>
              </button>
              {historyOpen && (
                <div className="mt-4">
                  <HistoryPanel history={history} />
                </div>
              )}
            </div>
          </>
        )}
        {view === 'running' && <ProcessView onProcessComplete={handleProcessComplete} />}
        {view === 'finished' && finalSummary && (
          <FinalOutputView
            summary={finalSummary}
            onAskAnother={handleAskAgain}
            onStartOver={handleStartOver}
            onReview={handleReturnToReview}
            history={history}
            runDetails={lastRunDetails}
          />
        )}
      </div>
    </div>
  );
}

export default App;
