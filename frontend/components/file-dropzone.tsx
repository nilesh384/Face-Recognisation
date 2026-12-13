"use client";

import { useRef, useState, type DragEvent, type ChangeEvent } from "react";
import { FileImage, ImagePlus, UploadCloud, X } from "lucide-react";
import { Button } from "@/components/ui/button";
import { cn } from "@/lib/utils";

type SingleFileDropzoneProps = {
  file: File | null;
  onChange: (file: File | null) => void;
  multiple?: false;
  accept?: string;
  hint?: string;
  className?: string;
};

type MultipleFileDropzoneProps = {
  file: File[];
  onChange: (file: File[]) => void;
  multiple: true;
  accept?: string;
  hint?: string;
  className?: string;
};

export function FileDropzone(props: SingleFileDropzoneProps | MultipleFileDropzoneProps) {
  const {
    file,
    accept = "image/jpeg,image/png,image/webp",
    hint = "JPG, PNG or WebP",
    className,
  } = props;
  const multiple = props.multiple === true;
  const inputRef = useRef<HTMLInputElement>(null);
  const [dragging, setDragging] = useState(false);
  const files = Array.isArray(file) ? file : file ? [file] : [];

  function choose(list: FileList | null) {
    if (!list) return;
    const selected = Array.from(list);
    if (props.multiple) props.onChange(selected);
    else props.onChange(selected[0] ?? null);
  }

  function handleDrop(event: DragEvent<HTMLDivElement>) {
    event.preventDefault();
    setDragging(false);
    choose(event.dataTransfer.files);
  }

  function handleChange(event: ChangeEvent<HTMLInputElement>) {
    choose(event.target.files);
    event.target.value = "";
  }

  return (
    <div
      onDragOver={(event) => {
        event.preventDefault();
        setDragging(true);
      }}
      onDragLeave={() => setDragging(false)}
      onDrop={handleDrop}
      className={cn(
        "rounded-2xl border border-dashed p-5 transition sm:p-7",
        dragging
          ? "border-primary bg-primary/5 shadow-glow"
          : "border-border bg-background/35 hover:border-primary/50",
        className,
      )}
    >
      <input
        ref={inputRef}
        className="hidden"
        type="file"
        accept={accept}
        multiple={multiple}
        onChange={handleChange}
      />
      {files.length ? (
        <div className="space-y-3">
          <div className="flex items-center justify-between gap-3">
            <div className="flex min-w-0 items-center gap-3">
              <span className="flex h-10 w-10 shrink-0 items-center justify-center rounded-xl bg-primary/10 text-primary">
                <FileImage className="h-5 w-5" />
              </span>
              <div className="min-w-0">
                <p className="truncate text-sm font-semibold">
                  {multiple ? `${files.length} images selected` : files[0]?.name}
                </p>
                <p className="text-xs text-muted-foreground">
                  {multiple
                    ? `${files.reduce((sum, item) => sum + item.size, 0) / 1024 / 1024 < 10 ? "Ready to upload" : "Large selection"}`
                    : `${((files[0]?.size || 0) / 1024 / 1024).toFixed(2)} MB · Ready to upload`}
                </p>
              </div>
            </div>
            <div className="flex gap-2">
              <Button
                type="button"
                variant="secondary"
                size="sm"
                onClick={() => inputRef.current?.click()}
              >
                <ImagePlus className="h-4 w-4" />
                Change
              </Button>
              <Button
                type="button"
                variant="ghost"
                size="icon"
                aria-label="Remove selected image"
                onClick={() => {
                  if (props.multiple) props.onChange([]);
                  else props.onChange(null);
                }}
              >
                <X className="h-4 w-4" />
              </Button>
            </div>
          </div>
          {multiple && (
            <div className="max-h-32 space-y-1 overflow-y-auto rounded-lg bg-muted/40 p-2">
              {files.map((item, index) => (
                <p key={`${item.name}-${index}`} className="truncate text-xs text-muted-foreground">
                  {String(index + 1).padStart(2, "0")} · {item.name}
                </p>
              ))}
            </div>
          )}
        </div>
      ) : (
        <button
          type="button"
          onClick={() => inputRef.current?.click()}
          className="flex w-full flex-col items-center text-center"
        >
          <span className="mb-3 flex h-12 w-12 items-center justify-center rounded-2xl bg-primary/10 text-primary">
            <UploadCloud className="h-6 w-6" />
          </span>
          <span className="text-sm font-semibold">
            Drop {multiple ? "images" : "an image"} here, or{" "}
            <span className="text-primary">browse files</span>
          </span>
          <span className="mt-1 text-xs text-muted-foreground">
            {hint}
          </span>
        </button>
      )}
    </div>
  );
}
