import React from 'react';
import type { AppConfig } from '../App';

interface StepProps {
  config: AppConfig;
  onConfigChange: (newConfig: Partial<AppConfig>) => void;
}

export const Step3_Question: React.FC<StepProps> = ({ config, onConfigChange }) => {
  return (
    <div className="bg-nord-panel border border-nord-border rounded-lg shadow-nord grid md:grid-cols-3 gap-x-8 gap-y-10 p-8">
      <div className="md:col-span-1">
        <h3 className="text-lg font-semibold text-nord-frost">Your Question</h3>
        <p className="mt-2 text-sm text-nord-snow leading-6">Provide the primary question or prompt that will guide the code generation. Be as specific as possible.</p>
      </div>
      <div className="md:col-span-2">
        <label className="block text-sm font-medium text-nord-frost">Main Prompt</label>
        <textarea
          className="w-full h-48 mt-2 bg-nord-bg border border-nord-border rounded-md px-3 py-2 focus:ring-2 focus:ring-nord-aurora-blue focus:border-nord-aurora-blue outline-none resize-y"
          value={config.startMessage}
          onChange={e => onConfigChange({ startMessage: e.target.value })}
          placeholder="e.g., Create a Python script that reads 'sales_data.csv', calculates the total monthly sales, and plots the result..."
        />
      </div>
    </div>
  );
};

