import { useEffect, useState } from "react";
import { Palette, Settings2 } from "lucide-react";

export type BackgroundPreference = {
  type: "gradient" | "image" | "color";
  value: string;
};

const PRESET_GRADIENTS = [
  "linear-gradient(135deg, #0f172a 0%, #1d4ed8 50%, #7c3aed 100%)",
  "linear-gradient(135deg, #111827 0%, #0f766e 55%, #14b8a6 100%)",
  "linear-gradient(135deg, #1f2937 0%, #7c2d12 50%, #f59e0b 100%)",
  "linear-gradient(135deg, #020617 0%, #312e81 50%, #db2777 100%)",
];

const STORAGE_KEY = "spsd-bot-background";

const DEFAULT_BACKGROUND: BackgroundPreference = {
  type: "gradient",
  value: PRESET_GRADIENTS[0],
};

function loadBackground(): BackgroundPreference {
  const raw = localStorage.getItem(STORAGE_KEY);
  if (!raw) {
    return DEFAULT_BACKGROUND;
  }
  try {
    return JSON.parse(raw) as BackgroundPreference;
  } catch {
    return DEFAULT_BACKGROUND;
  }
}

interface BackgroundPickerProps {
  onChange: (background: BackgroundPreference) => void;
}

export function BackgroundPicker({ onChange }: BackgroundPickerProps) {
  const [isOpen, setIsOpen] = useState(false);
  const [background, setBackground] = useState<BackgroundPreference>(
    loadBackground,
  );
  const [imageUrl, setImageUrl] = useState("");
  const [solidColor, setSolidColor] = useState("#0f172a");

  useEffect(() => {
    onChange(background);
    localStorage.setItem(STORAGE_KEY, JSON.stringify(background));
  }, [background, onChange]);

  const applyGradient = (value: string) => {
    setBackground({ type: "gradient", value });
  };

  const applyImage = () => {
    if (!imageUrl.trim()) {
      return;
    }
    setBackground({ type: "image", value: imageUrl.trim() });
  };

  const applyColor = (value: string) => {
    setSolidColor(value);
    setBackground({ type: "color", value });
  };

  return (
    <div className="background-picker">
      <button
        type="button"
        className="settings-button"
        aria-label="Change background"
        onClick={() => setIsOpen((open) => !open)}
      >
        <Settings2 size={20} />
      </button>

      {isOpen && (
        <div className="background-panel">
          <div className="panel-header">
            <Palette size={18} />
            <h3>Background</h3>
          </div>

          <div className="panel-section">
            <p>Gradients</p>
            <div className="gradient-grid">
              {PRESET_GRADIENTS.map((gradient) => (
                <button
                  key={gradient}
                  type="button"
                  className="gradient-swatch"
                  style={{ background: gradient }}
                  aria-label="Apply gradient background"
                  onClick={() => applyGradient(gradient)}
                />
              ))}
            </div>
          </div>

          <div className="panel-section">
            <p>Custom image URL</p>
            <div className="inline-form">
              <input
                type="url"
                placeholder="https://example.com/background.jpg"
                value={imageUrl}
                onChange={(event) => setImageUrl(event.target.value)}
              />
              <button type="button" onClick={applyImage}>
                Apply
              </button>
            </div>
          </div>

          <div className="panel-section">
            <p>Solid color</p>
            <input
              type="color"
              value={solidColor}
              onChange={(event) => applyColor(event.target.value)}
            />
          </div>
        </div>
      )}
    </div>
  );
}
