import React, { useState } from 'react';
import { QRCodeSVG } from 'qrcode.react';
import { Link2, Copy, RefreshCw, Trash2, Check, ExternalLink } from 'lucide-react';
import type { ElderLinkResponse } from '../../types';
import { formatDateTime } from '../../utils/formatters';

interface ElderLinkManagerProps {
  elderName: string;
  hasActiveLink: boolean;
  tokenExpiresAt: string | null;
  timezone: string;
  generatedLink: ElderLinkResponse | null;
  isGenerating: boolean;
  isRevoking: boolean;
  onGenerate: () => void;
  onRevoke: () => void;
}

export const ElderLinkManager: React.FC<ElderLinkManagerProps> = ({
  elderName,
  hasActiveLink,
  tokenExpiresAt,
  timezone,
  generatedLink,
  isGenerating,
  isRevoking,
  onGenerate,
  onRevoke,
}) => {
  const [copied, setCopied] = useState(false);

  const handleCopy = async () => {
    if (!generatedLink) return;
    try {
      await navigator.clipboard.writeText(generatedLink.url);
      setCopied(true);
      window.setTimeout(() => setCopied(false), 2500);
    } catch {
      setCopied(false);
    }
  };

  return (
    <div className="rounded-2xl border border-slate-200 bg-white p-6 shadow-sm">
      <div className="flex flex-wrap items-start justify-between gap-4">
        <div>
          <h2 className="flex items-center gap-2 text-lg font-bold text-winter-navy">
            <Link2 className="h-5 w-5 text-winter-teal" />
            Elder Access Link & QR Code
          </h2>
          <p className="mt-1 text-sm text-winter-slate">
            Open this private link on {elderName}&apos;s phone and tap{' '}
            <strong>Add to Home Screen</strong>. The raw token is hashed with SHA-256 on the server
            and never stored in plain text.
          </p>
        </div>
        <div className="flex items-center gap-2">
          <button
            type="button"
            disabled={isGenerating}
            onClick={onGenerate}
            className="inline-flex items-center gap-2 rounded-xl bg-winter-teal px-4 py-2 text-sm font-semibold text-white hover:bg-teal-800 disabled:opacity-60"
          >
            <RefreshCw className={`h-4 w-4 ${isGenerating ? 'animate-spin' : ''}`} />
            {hasActiveLink ? 'Regenerate Link' : 'Generate Elder Link'}
          </button>
          {hasActiveLink && (
            <button
              type="button"
              disabled={isRevoking}
              onClick={onRevoke}
              className="inline-flex items-center gap-1.5 rounded-xl border border-red-200 bg-red-50 px-3.5 py-2 text-sm font-semibold text-red-800 hover:bg-red-100 disabled:opacity-60"
            >
              <Trash2 className="h-4 w-4" />
              Revoke
            </button>
          )}
        </div>
      </div>

      {hasActiveLink && !generatedLink && (
        <p className="mt-4 rounded-xl bg-winter-mist/70 px-4 py-3 text-xs text-winter-slate">
          An active elder link is configured (expires {formatDateTime(tokenExpiresAt, timezone)}).
          For security, the token cannot be displayed again — click <strong>Regenerate Link</strong>{' '}
          to issue a new link and invalidate the previous one.
        </p>
      )}

      {generatedLink && (
        <div className="mt-5 grid grid-cols-1 gap-6 rounded-xl border border-teal-200 bg-teal-50/40 p-5 md:grid-cols-[auto,1fr]">
          <div className="flex flex-col items-center justify-center rounded-xl bg-white p-3 shadow-sm">
            <QRCodeSVG value={generatedLink.url} size={156} level="M" includeMargin />
            <span className="mt-1.5 text-[11px] font-medium text-winter-slate">
              Scan on elder&apos;s phone
            </span>
          </div>
          <div className="flex flex-col justify-between space-y-3">
            <div>
              <p className="text-xs font-semibold uppercase tracking-wide text-teal-900">
                One-time visible link (expires {formatDateTime(generatedLink.expires_at, timezone)})
              </p>
              <div className="mt-1.5 break-all rounded-lg border border-slate-200 bg-white p-3 font-mono text-xs text-winter-navy">
                {generatedLink.url}
              </div>
              <p className="mt-2 text-xs text-amber-900">{generatedLink.notice}</p>
            </div>
            <div className="flex flex-wrap gap-2">
              <button
                type="button"
                onClick={handleCopy}
                className="inline-flex items-center gap-1.5 rounded-lg bg-winter-navy px-3.5 py-2 text-xs font-semibold text-white hover:bg-winter-slate"
              >
                {copied ? <Check className="h-4 w-4" /> : <Copy className="h-4 w-4" />}
                {copied ? 'Copied Link' : 'Copy Link'}
              </button>
              <a
                href={generatedLink.relative_path}
                target="_blank"
                rel="noopener noreferrer"
                className="inline-flex items-center gap-1.5 rounded-lg border border-slate-300 bg-white px-3.5 py-2 text-xs font-semibold text-winter-navy hover:bg-slate-50"
              >
                <ExternalLink className="h-4 w-4" />
                Open Practice Check-In
              </a>
            </div>
          </div>
        </div>
      )}
    </div>
  );
};
