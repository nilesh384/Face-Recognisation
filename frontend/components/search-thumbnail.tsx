"use client";

import { useEffect, useState } from "react";
import { Fingerprint } from "lucide-react";
import { apiBaseUrl, getAccessToken } from "@/lib/api";

export function SearchThumbnail({
  url,
  alt,
}: {
  url: string | null;
  alt: string;
}) {
  const [objectUrl, setObjectUrl] = useState<string | null>(null);

  useEffect(() => {
    let disposed = false;
    let activeUrl: string | null = null;
    const controller = new AbortController();
    setObjectUrl(null);

    const token = getAccessToken();
    if (!url || !token) {
      return () => controller.abort();
    }

    const apiUrl = new URL(`${apiBaseUrl()}/`);
    const imageUrl = new URL(url, apiUrl);
    if (imageUrl.origin !== apiUrl.origin) {
      return () => controller.abort();
    }

    void fetch(imageUrl, {
      headers: { Authorization: `Bearer ${token}`, Accept: "image/*" },
      cache: "no-store",
      signal: controller.signal,
    })
      .then(async (response) => {
        if (response.status === 401) {
          window.dispatchEvent(new Event("auth:expired"));
          throw new Error("Session expired.");
        }
        if (!response.ok) throw new Error(`Thumbnail request failed: ${response.status}`);
        const blob = await response.blob();
        if (!blob.type.startsWith("image/")) throw new Error("Thumbnail response was not an image.");
        return URL.createObjectURL(blob);
      })
      .then((createdUrl) => {
        if (disposed) {
          URL.revokeObjectURL(createdUrl);
          return;
        }
        activeUrl = createdUrl;
        setObjectUrl(createdUrl);
      })
      .catch(() => undefined);

    return () => {
      disposed = true;
      controller.abort();
      if (activeUrl) URL.revokeObjectURL(activeUrl);
    };
  }, [url]);

  return objectUrl ? (
    // eslint-disable-next-line @next/next/no-img-element
    <img className="h-full w-full object-cover" src={objectUrl} alt={alt} />
  ) : (
    <Fingerprint className="h-7 w-7 text-muted-foreground/60" aria-hidden="true" />
  );
}
