import { Service } from '@angular/core';
import { httpResource } from '@angular/common/http';
import { Meta } from './models';

/** Reference data shared by the shell (trust strip) and the dashboard filters. Loaded once. */
@Service()
export class MetaStore {
  readonly meta = httpResource<Meta>(() => '/api/meta/');
}
