export interface User {
  authenticated: boolean;
  username?: string;
  name?: string;
  branch?: string;
  is_staff?: boolean;
}

export type Stage = 'New' | 'Quoted' | 'Won' | 'Lost';
export interface Enquiry {
  id: number;
  owner_name: string;
  branch: string;
  customer_name: string;
  contact_name: string;
  contact_phone: string;
  contact_email: string;
  mode: 'Air' | 'Sea';
  direction: string;
  origin: string;
  destination: string;
  volume_value: string;
  volume_unit: string;
  stage: Stage;
  follow_up_date: string;
  quoted_amount_inr: string | null;
  lost_reason: string;
  notes: string;
  created_at: string;
  updated_at: string;
  closed_at: string | null;
  events: { from_stage: string; to_stage: string; note: string; created_at: string }[];
  days_overdue: number | null;
}
export interface Followups { today: string; overdue: Enquiry[]; due_today: Enquiry[]; upcoming: Enquiry[]; stage_counts: Record<Stage, number>; }
export interface EnquiryMeta {
  today: string;
  salespeople: { username: string; name: string; branch: string }[];
  customers: string[];
  ports: Record<'Air' | 'Sea', { code: string; name: string }[]>;
  stages: Stage[];
  lost_reasons: string[];
  volume_units: Record<'Air' | 'Sea', { value: string; label: string }[]>;
  transitions: Record<Stage, Stage[]>;
}
