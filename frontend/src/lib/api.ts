export type FeatureType = "tryon" | "style_makeover" | "analyze" | "battle";

export interface InputImageRef {
  role: string;
  url: string;
  filename: string;
}

export interface OutfitAnalysisResult {
  overall_style: string;
  color_harmony: string;
  suitable_occasions: string[];
  highlights: string[];
  improvements: string[];
  shoes_and_accessories: string[];
  subjective_note: string;
}

export interface BattleOutfitEvaluation {
  outfit_index: number;
  outfit_label: string;
  occasion_fit_score: number;
  visual_harmony_score: number;
  style_summary: string;
  pros: string[];
  cons: string[];
}

export interface OutfitBattleResult {
  occasion: string;
  winner_index: number;
  winner_reason: string;
  evaluations: BattleOutfitEvaluation[];
  styling_tip: string;
  subjective_disclaimer: string;
}

export interface GenerationRecord {
  id: string;
  created_at: string;
  feature: FeatureType;
  model_name: string;
  prompt_version: string;
  experiment_tag: string;
  user_request: string;
  full_prompt: string;
  model_params: Record<string, unknown>;
  input_images: InputImageRef[];
  output_image_url: string | null;
  output_text: string | null;
  output_json: Record<string, unknown> | null;
  duration_ms: number;
  status: "success" | "error";
  error_message: string | null;
  reflection_notes: string;
  is_favorite: boolean;
  is_offline_demo: boolean;
}

export interface HealthResponse {
  status: string;
  api_key_configured: boolean;
  image_model: string;
  text_model: string;
  record_count: number;
}

export interface PromptVersionMeta {
  version: string;
  label: string;
  description: string;
  template: string;
}

export interface StylePresetMeta {
  id: string;
  name: string;
  subtitle: string;
  prompt_cue: string;
}

export interface MetaResponse {
  image_provider?: string;
  text_provider?: string;
  image_model: string;
  text_model: string;
  api_key_configured: boolean;
  tryon_prompt_versions: PromptVersionMeta[];
  style_presets: StylePresetMeta[];
  battle_occasions: string[];
}

async function parseJsonOrThrow<T>(res: Response): Promise<T> {
  if (!res.ok) {
    let detail = `HTTP ${res.status}`;
    try {
      const err = await res.json();
      if (err?.detail) detail = String(err.detail);
    } catch {
      // ignore non-json error body
    }
    throw new Error(detail);
  }
  return (await res.json()) as T;
}

export const api = {
  health: () => fetch("/api/health").then(parseJsonOrThrow<HealthResponse>),
  meta: () => fetch("/api/meta").then(parseJsonOrThrow<MetaResponse>),

  tryOn: (params: {
    personImage: File;
    garmentImage: File;
    promptVersion?: "V1" | "V2" | "V3" | "custom";
    customPrompt?: string;
    userNote?: string;
    experimentTag?: string;
    aspectRatio?: string;
  }) => {
    const fd = new FormData();
    fd.append("person_image", params.personImage);
    fd.append("garment_image", params.garmentImage);
    fd.append("prompt_version", params.promptVersion ?? "V3");
    if (params.customPrompt) fd.append("custom_prompt", params.customPrompt);
    if (params.userNote) fd.append("user_note", params.userNote);
    if (params.experimentTag) fd.append("experiment_tag", params.experimentTag);
    if (params.aspectRatio) fd.append("aspect_ratio", params.aspectRatio);
    return fetch("/api/tryon", { method: "POST", body: fd }).then(parseJsonOrThrow<GenerationRecord>);
  },

  styleMakeover: (params: {
    personImage: File;
    styleId?: string;
    customRequest?: string;
    experimentTag?: string;
    aspectRatio?: string;
  }) => {
    const fd = new FormData();
    fd.append("person_image", params.personImage);
    if (params.styleId) fd.append("style_id", params.styleId);
    if (params.customRequest) fd.append("custom_request", params.customRequest);
    if (params.experimentTag) fd.append("experiment_tag", params.experimentTag);
    if (params.aspectRatio) fd.append("aspect_ratio", params.aspectRatio);
    return fetch("/api/style-makeover", { method: "POST", body: fd }).then(parseJsonOrThrow<GenerationRecord>);
  },

  analyze: (params: { outfitImage?: File; recordId?: string; contextNote?: string }) => {
    const fd = new FormData();
    if (params.outfitImage) fd.append("outfit_image", params.outfitImage);
    if (params.recordId) fd.append("record_id", params.recordId);
    if (params.contextNote) fd.append("context_note", params.contextNote);
    return fetch("/api/analyze", { method: "POST", body: fd }).then(parseJsonOrThrow<GenerationRecord>);
  },

  battle: (params: {
    outfitImages?: File[];
    recordIds?: string[];
    occasion: string;
    customOccasion?: string;
  }) => {
    const fd = new FormData();
    fd.append("occasion", params.occasion);
    if (params.customOccasion) fd.append("custom_occasion", params.customOccasion);
    for (const file of params.outfitImages ?? []) {
      fd.append("outfit_images", file);
    }
    if (params.recordIds?.length) {
      fd.append("record_ids", params.recordIds.join(","));
    }
    return fetch("/api/battle", { method: "POST", body: fd }).then(parseJsonOrThrow<GenerationRecord>);
  },

  listRecords: (query?: {
    feature?: FeatureType;
    favoriteOnly?: boolean;
    experimentTag?: string;
    status?: "success" | "error";
    limit?: number;
  }) => {
    const sp = new URLSearchParams();
    if (query?.feature) sp.set("feature", query.feature);
    if (query?.favoriteOnly) sp.set("favorite_only", "true");
    if (query?.experimentTag) sp.set("experiment_tag", query.experimentTag);
    if (query?.status) sp.set("status", query.status);
    if (query?.limit) sp.set("limit", String(query.limit));
    const qs = sp.toString();
    return fetch(`/api/records${qs ? `?${qs}` : ""}`).then(parseJsonOrThrow<GenerationRecord[]>);
  },

  updateRecord: (
    id: string,
    body: {
      is_favorite?: boolean;
      experiment_tag?: string;
      reflection_notes?: string;
      is_offline_demo?: boolean;
    },
  ) =>
    fetch(`/api/records/${id}`, {
      method: "PATCH",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(body),
    }).then(parseJsonOrThrow<GenerationRecord>),

  deleteRecord: (id: string) =>
    fetch(`/api/records/${id}`, { method: "DELETE" }).then(parseJsonOrThrow<{ deleted: boolean; id: string }>),

  clearAllRecords: () =>
    fetch("/api/records?confirm=true", { method: "DELETE" }).then(
      parseJsonOrThrow<{ cleared: boolean; deleted_count: number }>,
    ),

  exportLabUrl: (format: "markdown" | "json", ids?: string[]) => {
    const sp = new URLSearchParams({ format });
    if (ids?.length) sp.set("ids", ids.join(","));
    return `/api/lab/export?${sp.toString()}`;
  },
};
