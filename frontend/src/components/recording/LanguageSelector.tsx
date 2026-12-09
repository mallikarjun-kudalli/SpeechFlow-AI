import { Check, Languages } from "lucide-react";
import {
  SUPPORTED_LANGUAGES,
  type LanguageCode,
} from "../../types/transcription";
import { cn } from "../../utils/cn";

interface LanguageSelectorProps {
  selectedLanguage: LanguageCode;
  onSelectLanguage: (language: LanguageCode) => void;
  disabled?: boolean;
}

export function LanguageSelector({
  selectedLanguage,
  onSelectLanguage,
  disabled = false,
}: LanguageSelectorProps) {
  return (
    <section aria-labelledby="language-selector-heading">
      <div className="mb-3 flex items-center justify-between gap-2">
        <div className="flex items-center gap-2">
          <Languages className="h-4 w-4 text-indigo-400" aria-hidden="true" />
          <h2
            id="language-selector-heading"
            className="text-xs font-medium tracking-wide text-zinc-300 uppercase"
          >
            Spoken Language
          </h2>
        </div>
        <span className="text-xs text-zinc-500">
          Select source language
        </span>
      </div>

      <div
        role="radiogroup"
        aria-label="Spoken language selection"
        className="grid grid-cols-2 gap-2.5 sm:grid-cols-4"
      >
        {SUPPORTED_LANGUAGES.map((language) => {
          const isSelected = language.code === selectedLanguage;
          return (
            <button
              key={language.code}
              type="button"
              role="radio"
              aria-checked={isSelected}
              disabled={disabled}
              onClick={() => onSelectLanguage(language.code)}
              className={cn(
                "group flex items-start justify-between gap-2 rounded-xl border px-3.5 py-3 text-left transition-all focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-indigo-500 disabled:cursor-not-allowed disabled:opacity-60",
                isSelected
                  ? "border-indigo-500/45 bg-indigo-500/[0.12] text-zinc-100"
                  : "border-white/[0.08] bg-[#111319] text-zinc-400 hover:border-white/[0.16] hover:bg-zinc-900/80 hover:text-zinc-200"
              )}
            >
              <div className="min-w-0">
                <span className="block truncate text-sm font-medium">
                  {language.label}
                </span>
                <span
                  className={cn(
                    "mt-0.5 block truncate text-xs",
                    isSelected ? "text-indigo-300/85" : "text-zinc-500"
                  )}
                >
                  {language.nativeLabel}
                </span>
              </div>

              <span
                className={cn(
                  "mt-0.5 flex h-4 w-4 shrink-0 items-center justify-center rounded-full border transition-colors",
                  isSelected
                    ? "border-indigo-400 bg-indigo-500 text-white"
                    : "border-zinc-700 bg-transparent"
                )}
                aria-hidden="true"
              >
                {isSelected && <Check className="h-2.5 w-2.5" strokeWidth={3} />}
              </span>
            </button>
          );
        })}
      </div>
    </section>
  );
}
