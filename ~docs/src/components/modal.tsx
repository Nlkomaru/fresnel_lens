import { type ReactNode, useEffect, useRef } from "react";

interface ModalProps {
    open: boolean;
    onClose: () => void;
    label: string;
    className: string;
    children: ReactNode;
}

// The <dialog> itself is the full-screen backdrop, so a click that targets it is a click outside the panel.
export function Modal({ open, onClose, label, className, children }: ModalProps) {
    const ref = useRef<HTMLDialogElement>(null);

    useEffect(() => {
        const dialog = ref.current;
        if (!open || !dialog) return;
        dialog.showModal();
        return () => dialog.close();
    }, [open]);

    return (
        <dialog
            ref={ref}
            className={`docs-modal ${className}`}
            aria-label={label}
            onClose={onClose}
            onClick={(event) => {
                if (event.target === event.currentTarget) onClose();
            }}
        >
            {open && children}
        </dialog>
    );
}
