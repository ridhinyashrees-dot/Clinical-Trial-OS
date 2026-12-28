
import React from 'react';
import {
  ShieldCheck,
  AlertCircle,
  CheckCircle2,
  ClipboardList
} from 'lucide-react';

import './screening-report.css';

function formatLabel(value) {
  if (!value) return 'Not available';

  return String(value)
    .replaceAll('_', ' ')
    .replace(/\b\w/g, c => c.toUpperCase());
}

export default function ScreeningReport({ application }) {
  const report = application?.screening_report;

  if (!report) {
    return (
      <div className="sr-notice">
        <AlertCircle size={18} />
        <div>
          <strong>Screening report not available</strong>
          <p>
            Share screening information through the AI
            assistant to begin preliminary screening.
          </p>
        </div>
      </div>
    );
  }

  const inclusion = report.inclusion_evaluations || [];
  const exclusion = report.exclusion_evaluations || [];
  const criteria = [...inclusion, ...exclusion];

  const met = criteria.filter(
    item => item.status === 'met'
  ).length;

  const unknown = criteria.filter(
    item => item.status === 'unknown'
  ).length;

  const missing = report.missing_information || [];

  function renderCriteria(items, title) {
    return (
      <details className="sr-details">
        <summary>
          {title} ({items.length})
        </summary>

        {items.map((item, index) => (
          <div
            className="sr-criterion"
            key={item.criterion_id || index}
          >
            <div className="sr-criterion-heading">
              <strong>{item.description}</strong>

              <span
                className={`sr-badge sr-${item.status}`}
              >
                {formatLabel(item.status)}
              </span>
            </div>

            <p>
              {item.manual_review_required &&
              item.reason?.includes(
                'Unsupported criterion category'
              )
                ? 'Requires assessment by the clinical team.'
                : item.reason}
            </p>

            {item.manual_review_required && (
              <small>Manual review required</small>
            )}
          </div>
        ))}
      </details>
    );
  }

  return (
    <section className="sr-panel">
      <div className="sr-heading">
        <span className="sr-icon">
          <ClipboardList size={23} />
        </span>

        <div>
          <h3>Preliminary screening report</h3>
          <small>Agent 2 · Eligibility screening</small>
        </div>
      </div>

      <h4>{report.trial_title}</h4>

      <span className="sr-status">
        {formatLabel(report.screening_status)}
      </span>

      <p>{report.screening_summary}</p>

      <div className="sr-stats">
        <div>
          <small>Total criteria</small>
          <strong>{criteria.length}</strong>
        </div>

        <div>
          <small>Criteria met</small>
          <strong>{met}</strong>
        </div>

        <div>
          <small>Unresolved</small>
          <strong>{unknown}</strong>
        </div>
      </div>

      <p className="sr-caption">
        Criterion counts are not an eligibility score.
        Meeting an exclusion criterion may prevent
        participation.
      </p>

      {missing.length > 0 && (
        <details className="sr-details">
          <summary>
            Information or review required ({missing.length})
          </summary>

          <ul className="sr-missing">
            {missing.map((item, index) => (
              <li key={index}>
                {String(item).replace(
                  ': Unsupported criterion category: manual_review',
                  ' — Clinical review required'
                )}
              </li>
            ))}
          </ul>
        </details>
      )}

      {renderCriteria(inclusion, 'Inclusion criteria')}
      {renderCriteria(exclusion, 'Exclusion criteria')}

      <div className="sr-notice">
        <ShieldCheck size={21} />

        <div>
          <strong>Recorded human decision</strong>

          <p>
            {formatLabel(application.clinical_decision)}
          </p>

          <small>
            Screening information is patient-reported.
            AI screening is not a final clinical decision.
          </small>
        </div>
      </div>

      {report.synthetic_data_notice && (
        <div className="sr-warning">
          <AlertCircle size={18} />
          <span>{report.synthetic_data_notice}</span>
        </div>
      )}

      <div className="sr-footer">
        <CheckCircle2 size={15} />
        Report ID: {report.report_id || 'Not available'}
      </div>
    </section>
  );
}
