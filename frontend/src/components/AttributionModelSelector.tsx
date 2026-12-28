import React, { useState } from 'react';
import type { AttributionModelInfo } from '../types';

interface AttributionModelSelectorProps {
  models?: AttributionModelInfo[];
  selectedModel?: string;
  onChange?: (model: string) => void;
  loading?: boolean;
}

const AttributionModelSelector: React.FC<AttributionModelSelectorProps> = ({
  models = [],
  selectedModel = 'last_touch',
  onChange,
  loading = false,
}) => {
  const [showDropdown, setShowDropdown] = useState(false);

  const handleSelect = (modelId: string) => {
    onChange?.(modelId);
    setShowDropdown(false);
  };

  const selectedLabel = models.find(m => m.id === selectedModel)?.name || selectedModel;

  if (loading) {
    return <div className="animate-pulse h-10 bg-slate-200 rounded w-48"></div>;
  }

  return (
    <div className="relative">
      <button
        onClick={() => setShowDropdown(!showDropdown)}
        className="px-3 py-2 bg-white border border-gray-300 rounded-lg text-left flex items-center justify-between hover:border-blue-400 transition-colors whitespace-nowrap"
      >
        <span className="text-sm text-gray-900">{selectedLabel}</span>
        <svg className="w-4 h-4 text-gray-400 ml-2" fill="none" stroke="currentColor" viewBox="0 0 24 24">
          <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M19 9l-7 7-7-7" />
        </svg>
      </button>
      {showDropdown && (
        <div className="absolute right-0 z-50 mt-1 w-64 bg-white border border-slate-200 rounded-lg shadow-lg max-h-64 overflow-y-auto">
          {models.map(model => (
            <button
              key={model.id}
              onClick={() => handleSelect(model.id)}
              className={`w-full px-3 py-2 text-left hover:bg-slate-50 transition-colors first:rounded-t-lg last:rounded-b-lg ${
                model.id === selectedModel ? 'bg-brand-50 text-brand-700' : 'text-slate-900'
              }`}
            >
              <div className="font-medium text-sm">{model.name}</div>
              <div className="text-xs text-slate-500">{model.description}</div>
            </button>
          ))}
        </div>
      )}
    </div>
  );
};

export default AttributionModelSelector;
