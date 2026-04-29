import React from 'react';
import type { AppConfig } from '../App';
import FormField from './FormField';
import ToggleSwitch from './ToggleSwitch';

interface StepProps {
  config: AppConfig;
  onConfigChange: (newConfig: Partial<AppConfig>) => void;
}


export const Step2_Behavior: React.FC<StepProps> = ({ config, onConfigChange }) => {

  const { behavior } = config;


  const handleToggle = (index: number, isChecked: boolean) => {
    const newToggles = [...behavior.toggled];
    newToggles[index] = isChecked;
    onConfigChange({ behavior: { ...behavior, toggled: newToggles } });
  };

  return (
    <div className="bg-nord-panel border border-nord-border rounded-lg shadow-nord grid md:grid-cols-3 gap-x-8 gap-y-10 p-8">
      <div className="md:col-span-1">
        <h3 className="text-lg font-semibold text-nord-frost">Generation Behavior</h3>
        <p className="mt-2 text-sm text-nord-snow leading-6">Configure the core parameters that control the generation process.</p>
      </div>
      <div className="md:col-span-2 space-y-8">
        <div className="grid grid-cols-1 md:grid-cols-2 gap-6">
          <FormField label="Timeout (ms)" description="Max time for user input."><input type="number" className="w-full bg-nord-bg border border-nord-border rounded-md px-3 py-2" value={behavior.userTimeout} onChange={e => onConfigChange({ behavior: { ...behavior, userTimeout: Number(e.target.value) } })} /></FormField>
          <FormField label="Reiterations" description="Max retry attempts."><input type="number" className="w-full bg-nord-bg border border-nord-border rounded-md px-3 py-2" value={behavior.reiterations} onChange={e => onConfigChange({ behavior: { ...behavior, reiterations: Number(e.target.value) } })} /></FormField>
        </div>
        <FormField label="System Size">
          <select className="w-full bg-nord-bg border border-nord-border rounded-md px-3 py-2" value={behavior.system} onChange={e => onConfigChange({ behavior: { ...behavior, system: e.target.value } })}>
            <option value="small">Small</option>
            <option value="medium">Medium</option>
            <option value="large">Large</option>
          </select>
        </FormField>
        <div className="space-y-4 pt-6 border-t border-nord-border">
           <h4 className="text-base font-semibold text-nord-frost">Interaction Toggles</h4>
          <ToggleSwitch label="Enable Feedback (Step 1)" checked={behavior.toggled[0]} onChange={isChecked => handleToggle(0, isChecked)} />
          <ToggleSwitch label="Enable Feedback (Step 2)" checked={behavior.toggled[1]} onChange={isChecked => handleToggle(1, isChecked)} />
          <ToggleSwitch label="Enable Feedback (Step 3)" checked={behavior.toggled[2]} onChange={isChecked => handleToggle(2, isChecked)} />
          <ToggleSwitch label="Save Final Output as JSON" checked={behavior.save} onChange={isChecked => onConfigChange({behavior:{ ...behavior,"save": isChecked }})} />
        </div>
      </div>
    </div>
  );
};

