import { PropsWithChildren, useState } from 'react';
import { Action } from './settings-ui';
import { ConfirmationDialog } from './confirmation-dialog';
import { IconButton } from '@/components/workspace/icon-button';

export function PopupButton({ label, children }: PropsWithChildren<{ label: string }>) {
  const [open, setOpen] = useState(false);
  return <>
    {label === 'Info' ? <IconButton label={label} icon="info" onPress={() => setOpen(true)} /> : <Action label={label} onPress={() => setOpen(true)} />}
    <ConfirmationDialog visible={open} title={label} onClose={() => setOpen(false)} footer={<Action label="Done" onPress={() => setOpen(false)} />}>
      {children}
    </ConfirmationDialog>
  </>;
}
