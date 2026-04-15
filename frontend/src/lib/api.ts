const BASE_URL = process.env.NEXT_PUBLIC_API_URL || "http://localhost:8020";

async function request<T>(path: string, opts?: RequestInit): Promise<T> {
  const res = await fetch(`${BASE_URL}${path}`, {
    headers: { "Content-Type": "application/json", ...opts?.headers },
    ...opts,
  });
  if (!res.ok) {
    const text = await res.text();
    throw new Error(`API ${res.status}: ${text}`);
  }
  return res.json() as Promise<T>;
}

// ── Types ────────────────────────────────────────────────────────────────

export type Genre =
  | "sci_fi" | "fantasy" | "drama" | "comedy"
  | "thriller" | "horror" | "romance" | "action" | "documentary";

export type JobStatus =
  | "pending" | "generating_story" | "generating_prompts"
  | "queued_video" | "generating_video" | "downloading"
  | "compiling" | "done" | "error";

export type GenerationStatus = "pending" | "generating" | "done" | "error";

export interface Show {
  id: number;
  title: string;
  genre: Genre;
  description: string;
  target_seasons: number;
  episodes_per_season: number;
  scenes_per_episode: number;
  created_at: string;
  generation_status: GenerationStatus;
}

export interface ShowCreate {
  title: string;
  genre: Genre;
  description: string;
  target_seasons: number;
  episodes_per_season: number;
  scenes_per_episode: number;
}

export interface Season {
  id: number;
  show_id: number;
  number: number;
  synopsis: string;
  created_at: string;
}

export interface Episode {
  id: number;
  season_id: number;
  number: number;
  title: string;
  synopsis: string;
  status: JobStatus;
  output_path: string | null;
  created_at: string;
}

export interface Scene {
  id: number;
  episode_id: number;
  number: number;
  description: string;
  video_prompt: string;
  duration_seconds: number;
  status: JobStatus;
  clip_path: string | null;
  created_at: string;
}

export interface VideoJob {
  id: number;
  scene_id: number;
  service: string;
  external_id: string | null;
  status: JobStatus;
  error_message: string | null;
  created_at: string;
  updated_at: string;
}

// ── API calls ────────────────────────────────────────────────────────────

export const api = {
  shows: {
    list: () => request<Show[]>("/shows/"),
    create: (data: ShowCreate) =>
      request<Show>("/shows/", { method: "POST", body: JSON.stringify(data) }),
    get: (id: number) => request<Show>(`/shows/${id}`),
    delete: (id: number) => request<void>(`/shows/${id}`, { method: "DELETE" }),
  },
  seasons: {
    list: (showId: number) => request<Season[]>(`/seasons/show/${showId}`),
  },
  episodes: {
    listBySeason: (seasonId: number) => request<Episode[]>(`/episodes/season/${seasonId}`),
    get: (id: number) => request<Episode>(`/episodes/${id}`),
    compile: (id: number) => request<Episode>(`/episodes/${id}/compile`, { method: "POST" }),
    queueAll: (id: number) => request(`/episodes/${id}/queue-all`, { method: "POST" }),
  },
  scenes: {
    listByEpisode: (episodeId: number) => request<Scene[]>(`/scenes/episode/${episodeId}`),
    queueVideo: (id: number) => request<Scene>(`/scenes/${id}/queue-video`, { method: "POST" }),
    updatePrompt: (id: number, video_prompt: string) =>
      request<Scene>(`/scenes/${id}/prompt`, {
        method: "PUT",
        body: JSON.stringify({ video_prompt }),
      }),
  },
  jobs: {
    list: () => request<VideoJob[]>("/jobs/"),
    pending: () => request<VideoJob[]>("/jobs/pending"),
  },
};
