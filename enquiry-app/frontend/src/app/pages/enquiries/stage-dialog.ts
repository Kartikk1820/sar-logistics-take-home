import { Component, ElementRef, inject, input, output, signal, viewChild } from '@angular/core';
import { FormsModule } from '@angular/forms';
import { EnquiryApi, fieldErrors } from '../../core/enquiry.api';
import { addDays } from '../../core/format';
import { Enquiry, EnquiryMeta, Stage } from '../../core/models';

export type StageAction = 'quote' | 'won' | 'lost' | 'reopen' | 'reschedule';

/** One small dialog for every stage change, so each rule (date for quotes, reason for losses) is asked for in context. */
@Component({
  selector: 'app-stage-dialog',
  imports: [FormsModule],
  template: `
    <dialog #dlg class="sheet small-sheet" aria-labelledby="sd-title">
      <form (ngSubmit)="submit()">
        <div class="sheet-head"><h2 id="sd-title">{{ title() }}</h2>
          <button type="button" class="btn ghost" (click)="dlg.close()" aria-label="Close">✕</button></div>
        <div class="sheet-body stack">
          @if (enquiry(); as e) {
            <p class="small muted">{{ e.customer_name }} · {{ e.origin }} → {{ e.destination }} ({{ e.mode }})</p>
          }
          @if (action() === 'quote' || action() === 'reopen' || action() === 'reschedule') {
            <div class="field">
              <label for="sd-date">{{ action() === 'reschedule' ? 'New follow-up date' : 'Chase this quote on' }}</label>
              <input id="sd-date" class="input" type="date" name="date" [(ngModel)]="date" [min]="meta().today" required />
              @if (errors()['follow_up_date']) { <span class="error-text">{{ errors()['follow_up_date'] }}</span> }
            </div>
          }
          @if (action() === 'quote') {
            <div class="field">
              <label for="sd-amt">Quoted amount (₹, optional)</label>
              <input id="sd-amt" class="input" type="number" min="0" step="any" name="amount" [(ngModel)]="amount" />
            </div>
          }
          @if (action() === 'lost') {
            <div class="field">
              <label for="sd-reason">Why was it lost?</label>
              <select id="sd-reason" class="input" name="reason" [(ngModel)]="reason" required>
                <option value="" disabled>Choose a reason…</option>
                @for (r of meta().lost_reasons; track r) { <option [value]="r">{{ r }}</option> }
              </select>
              @if (errors()['lost_reason']) { <span class="error-text">{{ errors()['lost_reason'] }}</span> }
            </div>
          }
          @if (action() === 'won') { <p>Mark this enquiry as <strong>won</strong>? It will leave the follow-up lists.</p> }
          @if (action() !== 'reschedule') {
            <div class="field">
              <label for="sd-note">Note (optional)</label>
              <input id="sd-note" class="input" name="note" [(ngModel)]="note" maxlength="300" />
            </div>
          }
          @if (errors()['to_stage'] || errors()['non_field_errors']) {
            <p class="error-text" role="alert">{{ errors()['to_stage'] || errors()['non_field_errors'] }}</p>
          }
        </div>
        <div class="sheet-foot">
          <button type="button" class="btn" (click)="dlg.close()">Cancel</button>
          <button type="submit" class="btn primary" [disabled]="saving()">Confirm</button>
        </div>
      </form>
    </dialog>
  `,
  styles: `.small-sheet { width: min(440px, 96vw); }`,
})
export class StageDialog {
  readonly meta = input.required<EnquiryMeta>();
  readonly done = output<Enquiry>();

  private readonly api = inject(EnquiryApi);
  private readonly dlg = viewChild.required<ElementRef<HTMLDialogElement>>('dlg');
  protected readonly enquiry = signal<Enquiry | null>(null);
  protected readonly action = signal<StageAction>('quote');
  protected readonly errors = signal<Record<string, string>>({});
  protected readonly saving = signal(false);
  protected date = '';
  protected amount: number | null = null;
  protected reason = '';
  protected note = '';

  protected title() {
    return { quote: 'Mark as quoted', won: 'Mark as won', lost: 'Mark as lost', reopen: 'Reopen enquiry', reschedule: 'Reschedule follow-up' }[this.action()];
  }

  open(e: Enquiry, action: StageAction) {
    this.enquiry.set(e);
    this.action.set(action);
    this.errors.set({});
    this.date = action === 'reschedule' ? e.follow_up_date < this.meta().today ? this.meta().today : e.follow_up_date : addDays(this.meta().today, 3);
    this.amount = e.quoted_amount_inr ? Number(e.quoted_amount_inr) : null;
    this.reason = '';
    this.note = '';
    this.dlg().nativeElement.showModal();
  }

  protected submit() {
    const e = this.enquiry();
    if (!e) return;
    const target: Record<Exclude<StageAction, 'reschedule'>, Stage> = { quote: 'Quoted', won: 'Won', lost: 'Lost', reopen: 'Quoted' };
    const a = this.action();
    const req = a === 'reschedule'
      ? this.api.update(e.id, { follow_up_date: this.date })
      : this.api.transition(e.id, {
          to_stage: target[a],
          follow_up_date: a === 'quote' || a === 'reopen' ? this.date : undefined,
          quoted_amount_inr: a === 'quote' && this.amount !== null ? this.amount : undefined,
          lost_reason: a === 'lost' ? this.reason : undefined,
          note: this.note || undefined,
        });
    this.saving.set(true);
    req.subscribe({
      next: (res) => { this.saving.set(false); this.dlg().nativeElement.close(); this.done.emit(res); },
      error: (err) => { this.saving.set(false); this.errors.set(fieldErrors(err)); },
    });
  }
}
