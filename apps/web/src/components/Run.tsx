import React from 'react';
import type { AppConfig } from '../App';
import ReviewItem from './ReviewItem';
interface Step4ReviewProps {
  config: AppConfig;
}



export const Step4_Review: React.FC<Step4ReviewProps> = ({ config }) => {
  return (
    <div className="bg-nord-panel border border-nord-border rounded-lg shadow-nord grid md:grid-cols-3 gap-x-8 gap-y-10 p-8">
      <div className="md:col-span-1">
        <h3 className="text-lg font-semibold text-nord-frost">Review Configuration</h3>
        <p className="mt-2 text-sm text-nord-snow leading-6">This is the final step. Please review all settings before running the process. You can go back to previous steps to make changes.</p>
      </div>
      <div className="md:col-span-2 space-y-6">
        <section>
          <h4 className="text-base font-semibold text-nord-frost pb-2 border-b border-nord-border">Data & Requirements</h4>
          <div className="mt-4 grid grid-cols-1 sm:grid-cols-2 gap-4">
            <ReviewItem label="Collection Name" value={config.dataSource.collection} />
            <ReviewItem label="Requirements File" value={config.dataSource.reqs} />
          </div>
        </section>
        <section>
          <h4 className="text-base font-semibold text-nord-frost pb-2 border-b border-nord-border">Behavior</h4>
          <div className="mt-4 grid grid-cols-1 sm:grid-cols-3 gap-4">
            <ReviewItem label="Timeout" value={`${config.behavior.userTimeout} ms`} />
            <ReviewItem label="Reiterations" value={config.behavior.reiterations} />
            <ReviewItem label="System Size" value={config.behavior.system} />
          </div>
          <div className="mt-4">
            <ReviewItem label="Save JSON Output" value={config.behavior.save ? 'Enabled' : 'Disabled'} />
          </div>
        </section>
        <section>
          <h4 className="text-base font-semibold text-nord-frost pb-2 border-b border-nord-border">Question</h4>
          <div className="mt-4">
            <ReviewItem label="Main Prompt" value={<pre className="whitespace-pre-wrap font-sans text-sm">{config.startMessage}</pre>} />
          </div>
        </section>
      </div>
    </div>
  );
};

