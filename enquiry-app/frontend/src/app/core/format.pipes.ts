import { Pipe, PipeTransform } from '@angular/core';
import { dateLabel, inrFull, inrShort, int, monthLabel, pct } from './format';

@Pipe({ name: 'inr' })
export class InrPipe implements PipeTransform {
  transform(v: number | null | undefined, style: 'short' | 'full' = 'short'): string {
    return style === 'full' ? inrFull(v) : inrShort(v);
  }
}

@Pipe({ name: 'pct' })
export class PctPipe implements PipeTransform {
  transform(v: number | null | undefined, digits = 1): string { return pct(v, digits); }
}

@Pipe({ name: 'int' })
export class IntPipe implements PipeTransform {
  transform(v: number | null | undefined): string { return int(v); }
}

@Pipe({ name: 'month' })
export class MonthPipe implements PipeTransform {
  transform(v: string | null | undefined): string { return monthLabel(v); }
}

@Pipe({ name: 'day' })
export class DayPipe implements PipeTransform {
  transform(v: string | null | undefined, withYear = true): string { return dateLabel(v, withYear); }
}

export const FORMAT_PIPES = [InrPipe, PctPipe, IntPipe, MonthPipe, DayPipe] as const;
