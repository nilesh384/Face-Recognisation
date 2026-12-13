export type User = {
  id: string;
  email: string;
  role: string;
  is_active: boolean;
  created_at: string;
};

export type Identity = {
  id: string;
  name: string;
  source: string;
  consent_status: string;
  embedding_count: number;
  created_at: string;
  details?: PersonDetails | null;
};

export type PersonDetails = {
  dob?: string;
  nationality?: string;
  gender?: string;
  height_cm?: number;
  weight_kg?: number;
  eye_color?: string;
  hair_color?: string;
  aliases?: string[];
  id_numbers?: Record<string, string>;
  address?: string;
  phone?: string;
  email?: string;
  occupation?: string;
  organization?: string;
  notes?: string;
  extra?: Record<string, unknown>;
};

export type IdentityList = {
  items: Identity[];
  total: number;
  page: number;
  page_size: number;
};

export type CaseStatus = "open" | "closed" | "archived";

export type CaseRecord = {
  id: string;
  title: string;
  description: string | null;
  status: CaseStatus;
  owner_id: string;
  created_at: string;
  updated_at: string;
};

export type CaseList = {
  items: CaseRecord[];
  total: number;
  page: number;
  page_size: number;
};

export type SearchMatch = {
  rank: number;
  identity_id: string;
  name: string;
  score: number;
  confidence: "high" | "medium" | "low";
  source: string;
  consent_status: string;
  thumbnail_url: string | null;
  result_id?: string;
  tag?: "confirmed" | "rejected" | "uncertain" | null;
  tag_reason?: string | null;
  details?: PersonDetails | null;
};

export type SearchResponse = {
  search_id: string;
  matched: boolean;
  message: string;
  query_face_index: number;
  faces_detected: number;
  threshold_used: number;
  results: SearchMatch[];
  created_at: string;
};

export type CaseSearch = {
  search_id: string;
  created_at: string;
  threshold: number;
  status: string;
};

export type CaseNote = {
  id: string;
  case_id: string;
  author_id: string;
  content: string;
  created_at: string;
};

export type Health = {
  status: string;
  db: string;
  timestamp: string;
  pool: Record<string, number>;
};

export type ClusterResponse = {
  groups: {
    cluster_id: number;
    face_count: number;
    representative_image_index: number;
  }[];
  total_faces: number;
  total_clusters: number;
};

export type IngestJobStatus = {
  job_id: string;
  identity_id: string;
  identity_name: string;
  status: "pending" | "running" | "done" | "failed";
  total: number;
  processed: number;
  succeeded: number;
  skipped: number;
  failed: number;
  percent: number;
};

export type IngestStartResponse = {
  job_id: string;
  identity_id: string;
  identity_name: string;
  total_files: number;
  stream_url: string;
};

export type IngestProgressEvent = IngestJobStatus & {
  type: "start" | "progress" | "done";
  filename?: string;
  file_status?: "ok" | "skipped" | "error";
  reason?: string;
  embedding_id?: string;
};
