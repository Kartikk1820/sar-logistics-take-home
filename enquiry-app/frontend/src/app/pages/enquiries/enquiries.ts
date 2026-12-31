import { Component, computed, inject, signal, viewChild } from '@angular/core';
import { httpResource } from '@angular/common/http';
import { AuthStore } from '../../core/auth';
import { DayPipe } from '../../core/format.pipes';
import { Enquiry, EnquiryMeta, Followups, Stage } from '../../core/models';
import { EnquiryCard } from './enquiry-card';
import { EnquiryForm } from './enquiry-form';
import { StageAction, StageDialog } from './stage-dialog';

@Component({
  selector: 'app-enquiries',
  imports: [EnquiryCard, EnquiryForm, StageDialog, DayPipe],
  templateUrl: './enquiries.html',
  styleUrl: './enquiries.scss',
})
export class EnquiriesPage {
  protected readonly user = inject(AuthStore).user;
  private readonly form = viewChild(EnquiryForm);
  private readonly stageDialog = viewChild(StageDialog);

  protected readonly search = signal('');
  /** Sales head only: narrow everyone's enquiries to one salesperson (username). */
  protected readonly owner = signal('');
  protected readonly stages: Stage[] = ['New', 'Quoted', 'Won', 'Lost'];

  protected readonly meta = httpResource<EnquiryMeta>(() => '/api/enquiries/meta/');
  private readonly ownerParam = computed(() => {
    const p: Record<string, string> = {};
    if (this.owner()) p['owner'] = this.owner();
    return p;
  });
  protected readonly followups = httpResource<Followups>(() => ({ url: '/api/enquiries/followups/', params: this.ownerParam() }));
  protected readonly list = httpResource<Enquiry[]>(() => ({
    url: '/api/enquiries/',
    params: { ...(this.search() ? { q: this.search() } : {}), ...this.ownerParam() } as Record<string, string>,
  }));

  protected readonly board = computed(() => {
    const all = this.list.hasValue() ? this.list.value() : [];
    return this.stages.map((s) => ({ stage: s, items: all.filter((e) => e.stage === s) }));
  });

  protected openNew() {
    this.form()?.open();
  }

  protected act(e: Enquiry, action: StageAction) {
    this.stageDialog()?.open(e, action);
  }

  protected refresh() {
    this.followups.reload();
    this.list.reload();
  }

}
