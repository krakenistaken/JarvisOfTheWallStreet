/**
 * Progress Stepper – Clean, compact, non-overlapping branch progress bar in English.
 */

import { Check, Loader2, AlertCircle, Clock } from 'lucide-react';

const STEPS = [
  { key: 'root', label: 'Core', text: 'text-sky-300', bgDone: 'bg-sky-500/20', bgLoad: 'bg-sky-500/15' },
  { key: 'management', label: 'Leadership', text: 'text-purple-300', bgDone: 'bg-purple-500/20', bgLoad: 'bg-purple-500/15' },
  { key: 'competitors', label: 'Competitors', text: 'text-rose-300', bgDone: 'bg-rose-500/20', bgLoad: 'bg-rose-500/15' },
  { key: 'subsidiaries', label: 'Subsidiaries', text: 'text-emerald-300', bgDone: 'bg-emerald-500/20', bgLoad: 'bg-emerald-500/15' },
  { key: 'revenue', label: 'Revenue', text: 'text-amber-300', bgDone: 'bg-amber-500/20', bgLoad: 'bg-amber-500/15' },
  { key: 'costs', label: 'Costs', text: 'text-rose-300', bgDone: 'bg-rose-500/20', bgLoad: 'bg-rose-500/15' },
];

export default function ProgressStepper({ statuses }) {
  return (
    <div className="glass-strong rounded-xl px-3.5 py-2 flex items-center gap-1.5 shadow-xl shadow-black/50 animate-slide-in">
      {STEPS.map((step, i) => {
        const status = statuses[step.key] || 'pending';
        return (
          <div key={step.key} className="flex items-center">
            <div className="flex items-center gap-1.5" title={step.label}>
              <StepIcon status={status} step={step} />
              <span
                className={`text-xs font-semibold hidden 2xl:inline transition-colors ${
                  status === 'done'
                    ? step.text
                    : status === 'loading'
                    ? 'text-white'
                    : status === 'error'
                    ? 'text-rose-300'
                    : 'text-slate-400'
                }`}
              >
                {step.label}
              </span>
            </div>
            {i < STEPS.length - 1 && (
              <div
                className={`w-3.5 h-px mx-1 ${
                  status === 'done' ? 'bg-slate-500' : 'bg-slate-700'
                }`}
              />
            )}
          </div>
        );
      })}
    </div>
  );
}

function StepIcon({ status, step }) {
  if (status === 'done') {
    return (
      <div className={`w-5 h-5 rounded-full ${step.bgDone} flex items-center justify-center`}>
        <Check className={`w-3 h-3 ${step.text}`} />
      </div>
    );
  }
  if (status === 'loading') {
    return (
      <div className={`w-5 h-5 rounded-full ${step.bgLoad} flex items-center justify-center`}>
        <Loader2 className={`w-3 h-3 ${step.text} animate-spin`} />
      </div>
    );
  }
  if (status === 'error') {
    return (
      <div className="w-5 h-5 rounded-full bg-rose-500/20 flex items-center justify-center">
        <AlertCircle className="w-3 h-3 text-rose-300" />
      </div>
    );
  }
  return (
    <div className="w-5 h-5 rounded-full bg-surface-700 flex items-center justify-center">
      <Clock className="w-3 h-3 text-slate-400" />
    </div>
  );
}
