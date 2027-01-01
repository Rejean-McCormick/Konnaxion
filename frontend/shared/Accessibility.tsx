'use client';

import { useEffect } from 'react';

import { installAccessibility } from '@/koa-accessibility.mjs';

export default function Accessibility() {
  useEffect(() => installAccessibility(), []);
  return null;
}
