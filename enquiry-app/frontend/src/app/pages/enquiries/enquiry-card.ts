import { Component, input, output } from '@angular/core';
import { DayPipe, InrPipe } from '../../core/format.pipes';
import { Enquiry } from '../../core/models';
import { StageAction } from './stage-dialog';

@Component({
  selector: 'app-enquiry-card',
  imports: [DayPipe, InrPipe],
  template: `
    @let e = enquiry();
    <article class="ecard" [class.overdue]="(e.days_overdue ?? 0) > 0" [attr.aria-label]="e.customer_name">
      <div class="row top">
        <strong class="cust">{{ e.customer_name }}</strong>
        <span class="spacer"></span>
        <span class="pill" [class.good]="e.stage === 'Won'" [class.bad]="e.stage === 'Lost'" [class.warn]="e.stage === 'Quoted'" [class.neutral]="e.stage === 'New'">{{ e.stage }}</span>
      </div>
      <div class="small">{{ e.origin }} → {{ e.destination }} · {{ e.mode }} {{ e.direction }} · {{ +e.volume_value }} {{ e.volume_unit === 'teu' ? 'TEU' : e.volume_unit === 'cbm' ? 'CBM' : 'kg' }}</div>
      <div class="small muted">{{ e.contact_name }}@if (e.contact_phone) { · {{ e.contact_phone }} } · {{ e.owner_name }}</div>
      @if (e.stage === 'New' || e.stage === 'Quoted') {
        <div class="small fu" [class.late]="(e.days_overdue ?? 0) > 0">
          Follow up {{ e.follow_up_date | day: false }}
          @if ((e.days_overdue ?? 0) > 0) { · <strong>{{ e.days_overdue }} {{ e.days_overdue === 1 ? 'day' : 'days' }} overdue</strong> }
          @else if (e.days_overdue === 0) { · <strong>today</strong> }
        </div>
      } @else if (e.stage === 'Lost' && e.lost_reason) {
        <div class="small muted">Lost: {{ e.lost_reason }}</div>
      }
      @if (e.quoted_amount_inr) { <div class="small">Quoted {{ +e.quoted_amount_inr | inr: 'full' }}</div> }
      <div class="row actions">
        @switch (e.stage) {
          @case ('New') {
            <button class="btn sm" (click)="act.emit('quote')">Mark quoted</button>
            <button class="btn sm" (click)="act.emit('reschedule')">Reschedule</button>
            <button class="btn sm bad" (click)="act.emit('lost')">Lost</button>
          }
          @case ('Quoted') {
            <button class="btn sm good" (click)="act.emit('won')">Won</button>
            <button class="btn sm" (click)="act.emit('reschedule')">Reschedule</button>
            <button class="btn sm bad" (click)="act.emit('lost')">Lost</button>
          }
          @default { <button class="btn sm" (click)="act.emit('reopen')">Reopen</button> }
        }
      </div>
    </article>
  `,
  styles: `
    .ecard { background: #fff; border: 1px solid var(--line); border-radius: 9px; padding: 10px 12px; display: flex; flex-direction: column; gap: 3px; }
    .ecard.overdue { border-left: 3px solid var(--bad); }
    .cust { color: var(--navy); }
    .fu.late { color: var(--bad); }
    .actions { margin-top: 6px; gap: 6px; }
  `,
})
export class EnquiryCard {
  readonly enquiry = input.required<Enquiry>();
  readonly act = output<StageAction>();
}
