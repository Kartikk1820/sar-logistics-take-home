/** Shapes returned by the Django API (see backend/shipments/services.py). */

export type Filters = Partial<Record<'month' | 'zone' | 'branch' | 'salesperson' | 'mode' | 'direction', string>>;
export const FILTER_KEYS = ['month', 'zone', 'branch', 'salesperson', 'mode', 'direction'] as const;

export interface Kpis {
  revenue: number;
  cost: number;
  gp: number;
  gp_pct: number | null;
  jobs: number;
  cancelled_jobs?: number;
  avg_days_to_pay: number | null;
  paid_invoices: number;
  open_count: number;
  open_amount: number;
  overdue_count: number;
  overdue_amount: number;
  uninvoiced_amount: number;
}

export interface ZoneRow extends Kpis { zone: string; }
export interface BranchRow extends Kpis { branch: string; zone: string; }
export interface PersonRow extends Kpis {
  salesperson: string;
  branch: string;
  avg_job_value: number | null;
  rank_revenue: number;
  rank_gp: number;
}
export interface TrendRow extends Kpis { booking_month: string; }
export interface Takeaway { tone: 'neutral' | 'good' | 'bad' | 'warn'; text: string; }

export interface Dashboard {
  as_of: string;
  filters: Filters;
  kpis: Kpis;
  previous: Kpis | null;
  previous_month: string | null;
  zones: ZoneRow[];
  branches: BranchRow[];
  salespeople: PersonRow[];
  trend: TrendRow[];
  takeaways: Takeaway[];
}

export interface ExceptionRow {
  job_no: string;
  booking_date: string;
  branch: string;
  zone: string;
  salesperson: string;
  customer: string;
  mode: string;
  direction: string;
  route: string;
  status: string;
  revenue: number;
  gp: number;
  amount: number;
  age_days: number | null;
  invoice_date: string | null;
  action: string;
  detail: string;
}
export interface ExceptionCategory {
  key: string;
  title: string;
  tone: 'bad' | 'warn' | 'info' | 'watch';
  description: string;
  watch: boolean;
  count: number;
  amount: number;
  rows: ExceptionRow[];
}
export interface ExceptionsResponse { as_of: string; month_ignored: boolean; categories: ExceptionCategory[]; }

export interface FxInfo { source: string; source_url: string; retrieved: string; usd_inr: Record<string, string>; aed_per_usd_peg: string; }
export interface Meta {
  as_of: string;
  months: string[];
  zones: string[];
  branches: { branch: string; zone: string }[];
  salespeople: { salesperson: string; branch: string }[];
  modes: string[];
  directions: string[];
  trust: {
    rows_read: number;
    unique_jobs: number;
    live_jobs: number;
    amounts_corrected: number;
    dates_corrected: number;
    duplicates_removed: number;
    converted_jobs: number;
    flagged_jobs: number;
    fx: FxInfo;
  };
  thresholds: { overdue_days: number; month_basis: string };
}

export type Tier = 'clean' | 'fixed' | 'ask' | 'not_ours';
export interface JobIssue { rule: string; title: string; action: string; tier: Tier; field: string; raw_value: string; clean_value: string; note: string; confidence: string; }
export interface JobDetail {
  job_no: string; source_row: number; booking_date: string; branch: string; zone: string; salesperson: string;
  customer: string; mode: string; direction: string; origin: string; destination: string; status: string;
  currency: string; fx_rate: number; revenue_orig: number; cost_orig: number; revenue_inr: number; cost_inr: number;
  gp_inr: number; gp_pct: number | null; invoice_date: string | null; payment_date: string | null;
  days_to_pay: number | null; days_outstanding: number | null; is_cancelled: boolean;
  dq_status: Tier; dq_label: string; dq_answer: string;
  raw: Record<string, string>; issues: JobIssue[];
}

export interface WaterfallStep { step: string; label: string; note: string; rows: number; revenue: number; cost: number; gp: number; gp_pct: number; }
export interface DqRule {
  id: string; title: string; action: 'fixed' | 'excluded' | 'flagged'; tier: Tier; tier_label: string; description: string; why: string;
  send_back: boolean; fix_at_source: string; count: number; jobs: number; branch_scope: boolean;
  examples: { job_no: string; branch: string; field: string; raw_value: string; clean_value: string; note: string }[];
  by_branch: Record<string, number>;
}
export interface DqTier {
  key: Tier; label: string; question: string; answer: string; owner: string;
  jobs: number; revenue: number; gp: number; revenue_share: number;
  rules: { id: string; title: string; count: number }[];
}
export interface DataQuality {
  tiers: DqTier[];
  summary: {
    source_file: string; rows_read: number; unique_jobs: number; live_jobs: number; cancelled_jobs: number;
    as_of: string; booking_window: string[]; fx: FxInfo; waterfall: WaterfallStep[];
    date_impact: { naive_distinct_months: number; naive_rows_outside_window: number; naive_avg_days_to_pay: number; naive_negative_durations: number; clean_avg_days_to_pay: number };
    rule_counts: Record<string, number>;
  };
  headline: { before: WaterfallStep; after: WaterfallStep; revenue_change: number; gp_change: number; gp_pct_change: number };
  rules: DqRule[];
  scorecard: { branch: string; zone: string; jobs: number; issues: number; per_100_jobs: number; by_rule: Record<string, number> }[];
}
