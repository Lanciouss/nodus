import { Fragment, type PropsWithChildren } from 'react';
export function MorphingPageTransition({ children }: PropsWithChildren) { return <Fragment>{children}</Fragment>; }
export function MorphingPageTransitionHost() { return null; }
export function runMorphNavigation(change: () => void, _reverse = false, _destination?: string) { change(); }
