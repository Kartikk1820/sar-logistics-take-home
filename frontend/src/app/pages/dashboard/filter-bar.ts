import { Component, computed, input, output } from '@angular/core';
import { MonthPipe } from '../../core/format.pipes';
import { Filters, Meta } from '../../core/models';

/** Six filters. Branch options follow the zone, salesperson options follow branch/zone. */
@Component({
  selector: 'app-filter-bar',
  imports: [MonthPipe],
  template: `
    <form class="filters card" role="search" aria-label="Dashboard filters" (submit)="$event.preventDefault()">
      <div class="field">
        <label for="f-month">Month (booked)</label>
        <select id="f-month" class="input" [value]="filters().month ?? ''" (change)="set('month', $any($event.target).value)">
          <option value="">All 3 months</option>
          @for (m of meta().months; track m) { <option [value]="m">{{ m | month }}</option> }
        </select>
      </div>
      <div class="field">
        <label for="f-zone">Zone</label>
        <select id="f-zone" class="input" [value]="filters().zone ?? ''" (change)="setZone($any($event.target).value)">
          <option value="">All zones</option>
          @for (z of meta().zones; track z) { <option [value]="z">{{ z }}</option> }
        </select>
      </div>
      <div class="field">
        <label for="f-branch">Branch</label>
        <select id="f-branch" class="input" [value]="filters().branch ?? ''" (change)="setBranch($any($event.target).value)">
          <option value="">All branches</option>
          @for (b of branches(); track b.branch) { <option [value]="b.branch">{{ b.branch }}</option> }
        </select>
      </div>
      <div class="field">
        <label for="f-sp">Salesperson</label>
        <select id="f-sp" class="input" [value]="filters().salesperson ?? ''" (change)="set('salesperson', $any($event.target).value)">
          <option value="">All salespeople</option>
          @for (s of people(); track s.salesperson) { <option [value]="s.salesperson">{{ s.salesperson }}</option> }
        </select>
      </div>
      <div class="field">
        <label for="f-mode">Mode</label>
        <select id="f-mode" class="input" [value]="filters().mode ?? ''" (change)="set('mode', $any($event.target).value)">
          <option value="">Air + Sea</option>
          @for (m of meta().modes; track m) { <option [value]="m">{{ m }}</option> }
        </select>
      </div>
      <div class="field">
        <label for="f-dir">Direction</label>
        <select id="f-dir" class="input" [value]="filters().direction ?? ''" (change)="set('direction', $any($event.target).value)">
          <option value="">Import + Export</option>
          @for (d of meta().directions; track d) { <option [value]="d">{{ d }}</option> }
        </select>
      </div>
      <div class="field reset">
        <span class="label" aria-hidden="true">&nbsp;</span>
        <button type="button" class="btn" (click)="changed.emit({})" [disabled]="!active()">Reset</button>
      </div>
    </form>
  `,
  styles: `
    .filters { display: grid; grid-template-columns: repeat(6, minmax(120px, 1fr)) auto; gap: 10px; padding: 12px; }
    @media (max-width: 1100px) { .filters { grid-template-columns: repeat(3, 1fr); } }
    @media (max-width: 560px) { .filters { grid-template-columns: 1fr 1fr; } }
  `,
})
export class FilterBar {
  readonly meta = input.required<Meta>();
  readonly filters = input.required<Filters>();
  readonly changed = output<Filters>();

  protected readonly active = computed(() => Object.keys(this.filters()).length > 0);
  protected readonly branches = computed(() => {
    const z = this.filters().zone;
    return this.meta().branches.filter((b) => !z || b.zone === z);
  });
  protected readonly people = computed(() => {
    const { zone, branch } = this.filters();
    const inZone = new Set(this.meta().branches.filter((b) => !zone || b.zone === zone).map((b) => b.branch));
    return this.meta().salespeople.filter((s) => (branch ? s.branch === branch : inZone.has(s.branch)));
  });

  protected set(key: keyof Filters, value: string) {
    this.changed.emit({ ...this.filters(), [key]: value || undefined });
  }

  protected setZone(zone: string) {
    const f = { ...this.filters(), zone: zone || undefined };
    const branchZone = this.meta().branches.find((b) => b.branch === f.branch)?.zone;
    if (zone && branchZone && branchZone !== zone) {
      f.branch = undefined;
      f.salesperson = undefined;
    }
    this.changed.emit(f);
  }

  protected setBranch(branch: string) {
    const f = { ...this.filters(), branch: branch || undefined };
    const spBranch = this.meta().salespeople.find((s) => s.salesperson === f.salesperson)?.branch;
    if (branch && spBranch && spBranch !== branch) f.salesperson = undefined;
    if (branch) f.zone = this.meta().branches.find((b) => b.branch === branch)?.zone;
    this.changed.emit(f);
  }
}
