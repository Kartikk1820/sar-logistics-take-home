import { HttpClient } from '@angular/common/http';
import { Service, inject } from '@angular/core';
import { Observable } from 'rxjs';
import { Enquiry, Stage } from './models';

export interface TransitionBody {
  to_stage: Stage;
  follow_up_date?: string;
  quoted_amount_inr?: number | null;
  lost_reason?: string;
  note?: string;
}

/** Writes for the enquiry tracker. Reads use httpResource in the page. The browser adds the CSRF header itself. */
@Service()
export class EnquiryApi {
  private readonly http = inject(HttpClient);

  create(body: Partial<Enquiry>): Observable<Enquiry> {
    return this.http.post<Enquiry>('/api/enquiries/', body);
  }
  update(id: number, body: Partial<Enquiry>): Observable<Enquiry> {
    return this.http.patch<Enquiry>(`/api/enquiries/${id}/`, body);
  }
  transition(id: number, body: TransitionBody): Observable<Enquiry> {
    return this.http.post<Enquiry>(`/api/enquiries/${id}/transition/`, body);
  }
}

/** Turn a DRF 400 body into { field: 'message' }. */
export function fieldErrors(err: unknown): Record<string, string> {
  const body = (err as { error?: unknown })?.error;
  if (!body || typeof body !== 'object') return { non_field_errors: 'Something went wrong. Please try again.' };
  const out: Record<string, string> = {};
  for (const [k, v] of Object.entries(body as Record<string, unknown>)) out[k] = Array.isArray(v) ? String(v[0]) : String(v);
  return out;
}
