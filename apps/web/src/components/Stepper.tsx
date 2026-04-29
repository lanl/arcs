import React from 'react';

interface StepperProps {
  currentStep: number;
  totalSteps: number;
  onNext: () => void;
  onPrevious: () => void;
  onRun: () => void;
}

const Step = ({ index, label, isCompleted, isActive }: { index: number; label: string; isCompleted: boolean; isActive: boolean; }) => (
  <div className="flex items-center gap-3">
    <div className={`w-8 h-8 rounded-full flex items-center justify-center font-bold border-2 transition-all duration-300 ${isActive ? 'border-nord-aurora-blue text-nord-frost' : isCompleted ? 'bg-nord-aurora-blue border-nord-aurora-blue text-nord-bg' : 'border-nord-border text-nord-snow'}`}>
      {isCompleted ? '✓' : index + 1}
    </div>
    <span className={`font-medium transition-colors duration-300 ${isActive || isCompleted ? 'text-nord-frost' : 'text-nord-snow'}`}>{label}</span>
  </div>
);

export const Stepper: React.FC<StepperProps> = ({ currentStep, totalSteps, onNext, onPrevious, onRun }) => {
  const stepLabels = ['Data Sources', 'Behavior', 'Question', 'Review'];

  return (
    <header className="flex items-center justify-between">
      <div className="flex items-center">
        {stepLabels.map((label, index) => {
          const isActive = index + 1 === currentStep;
          const isCompleted = index + 1 < currentStep;
          return (
            <React.Fragment key={index}>
              <Step index={index} label={label} isActive={isActive} isCompleted={isCompleted} />
              {index < stepLabels.length - 1 && (
                <div className="flex-1 h-1 rounded-full bg-nord-panel relative mx-4 w-24">
                  <div className="absolute top-0 left-0 h-1 rounded-full bg-nord-aurora-blue transition-all duration-500 ease-in-out" style={{ width: isCompleted ? '100%' : '0%' }} />
                </div>
              )}
            </React.Fragment>
          );
        })}
      </div>
      <div className="flex items-center gap-4">
        {currentStep > 1 && (<button className="px-4 py-2 flex items-center gap-2 text-sm font-medium bg-nord-panel border border-nord-border text-nord-snow rounded-md shadow-nord transform transition-all duration-200 ease-in-out hover:bg-nord-border hover:-translate-y-0.5 hover:shadow-lg active:translate-y-0 active:scale-95" onClick={onPrevious}><svg xmlns="http://www.w3.org/2000/svg" className="h-5 w-5" viewBox="0 0 20 20" fill="currentColor"><path fillRule="evenodd" d="M7.707 14.707a1 1 0 01-1.414 0l-4-4a1 1 0 010-1.414l4-4a1 1 0 011.414 1.414L5.414 9H17a1 1 0 110 2H5.414l2.293 2.293a1 1 0 010 1.414z" clipRule="evenodd" /></svg>Previous</button>)}
        <button className="px-4 py-2 flex items-center gap-2 text-sm font-medium text-nord-bg bg-nord-aurora-blue rounded-md shadow-nord transform transition-all duration-200 ease-in-out hover:opacity-90 hover:-translate-y-0.5 hover:shadow-lg active:translate-y-0 active:scale-95" onClick={currentStep < totalSteps ? onNext : onRun}>
          {currentStep < totalSteps ? 'Next step' : 'Run Process'}
          <svg xmlns="http://www.w3.org/2000/svg" className="h-5 w-5" viewBox="0 0 20 20" fill="currentColor"><path fillRule="evenodd" d="M12.293 5.293a1 1 0 011.414 0l4 4a1 1 0 010 1.414l-4 4a1 1 0 01-1.414-1.414L14.586 11H3a1 1 0 110-2h11.586l-2.293-2.293a1 1 0 010-1.414z" clipRule="evenodd" /></svg>
        </button>
      </div>
    </header>
  );
};

