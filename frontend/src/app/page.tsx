"use client";

import { useState, useEffect, useRef } from "react";
import { api, type Show, type ShowCreate, type Genre } from "@/lib/api";
import Link from "next/link";

const GENRES: Genre[] = [
  "sci_fi", "fantasy", "drama", "comedy",
  "thriller", "horror", "romance", "action", "documentary",
];

const genreLabel = (g: Genre) =>
  g.replace("_", " ").replace(/\b\w/g, (c) => c.toUpperCase());

const GENERATION_STATUS_CONFIG: Record<string, { label: string; className: string }> = {
  pending: { label: "Pending", className: "text-gray-500 bg-gray-800" },
  generating: { label: "Generating story...", className: "text-blue-300 bg-blue-900/40 animate-pulse" },
  done: { label: "Ready", className: "text-green-400 bg-green-900/30" },
  error: { label: "Generation failed", className: "text-red-400 bg-red-900/30" },
};

export default function ShowsPage() {
  const [shows, setShows] = useState<Show[]>([]);
  const [loading, setLoading] = useState(true);
  const [creating, setCreating] = useState(false);
  const [form, setForm] = useState<ShowCreate>({
    title: "",
    genre: "sci_fi",
    description: "",
    target_seasons: 1,
    episodes_per_season: 6,
    scenes_per_episode: 6,
  });

  const pollRef = useRef<ReturnType<typeof setInterval> | null>(null);

  const fetchShows = async () => {
    try {
      const data = await api.shows.list();
      setShows(data);
      // Poll every 3s while any show is still generating
      const anyGenerating = data.some((s) => s.generation_status === "generating");
      if (anyGenerating && !pollRef.current) {
        pollRef.current = setInterval(async () => {
          const refreshed = await api.shows.list();
          setShows(refreshed);
          if (!refreshed.some((s) => s.generation_status === "generating")) {
            clearInterval(pollRef.current!);
            pollRef.current = null;
          }
        }, 3000);
      }
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    fetchShows();
    return () => {
      if (pollRef.current) clearInterval(pollRef.current);
    };
  }, []);

  const handleCreate = async (e: React.FormEvent) => {
    e.preventDefault();
    setCreating(true);
    try {
      await api.shows.create(form);
      await fetchShows();
      setForm({ title: "", genre: "sci_fi", description: "", target_seasons: 1, episodes_per_season: 6, scenes_per_episode: 6 });
    } finally {
      setCreating(false);
    }
  };

  const handleDelete = async (id: number) => {
    if (!confirm("Delete this show and all its content?")) return;
    await api.shows.delete(id);
    setShows((prev) => prev.filter((s) => s.id !== id));
  };

  return (
    <div>
      <h1 className="text-2xl font-bold mb-6 text-purple-400">Your Shows</h1>

      {/* Create form */}
      <div className="bg-[#1a1a24] border border-[#2a2a38] rounded-xl p-6 mb-8">
        <h2 className="text-lg font-semibold mb-4">Create New Show</h2>
        <form onSubmit={handleCreate} className="grid grid-cols-1 md:grid-cols-2 gap-4">
          <div className="md:col-span-2">
            <label className="block text-sm text-gray-400 mb-1">Title</label>
            <input
              className="w-full bg-[#0f0f14] border border-[#2a2a38] rounded-lg px-3 py-2 text-white focus:outline-none focus:border-purple-500"
              value={form.title}
              onChange={(e) => setForm({ ...form, title: e.target.value })}
              required
              placeholder="e.g. Stellar Horizons"
            />
          </div>
          <div className="md:col-span-2">
            <label className="block text-sm text-gray-400 mb-1">Concept / Description</label>
            <textarea
              className="w-full bg-[#0f0f14] border border-[#2a2a38] rounded-lg px-3 py-2 text-white focus:outline-none focus:border-purple-500 h-20"
              value={form.description}
              onChange={(e) => setForm({ ...form, description: e.target.value })}
              placeholder="Describe the show concept, characters, world..."
              required
            />
          </div>
          <div>
            <label className="block text-sm text-gray-400 mb-1">Genre</label>
            <select
              className="w-full bg-[#0f0f14] border border-[#2a2a38] rounded-lg px-3 py-2 text-white focus:outline-none focus:border-purple-500"
              value={form.genre}
              onChange={(e) => setForm({ ...form, genre: e.target.value as Genre })}
            >
              {GENRES.map((g) => (
                <option key={g} value={g}>{genreLabel(g)}</option>
              ))}
            </select>
          </div>
          <div>
            <label className="block text-sm text-gray-400 mb-1">Seasons</label>
            <input
              type="number" min={1} max={10}
              className="w-full bg-[#0f0f14] border border-[#2a2a38] rounded-lg px-3 py-2 text-white focus:outline-none focus:border-purple-500"
              value={form.target_seasons}
              onChange={(e) => setForm({ ...form, target_seasons: parseInt(e.target.value) })}
            />
          </div>
          <div>
            <label className="block text-sm text-gray-400 mb-1">Episodes per Season</label>
            <input
              type="number" min={1} max={26}
              className="w-full bg-[#0f0f14] border border-[#2a2a38] rounded-lg px-3 py-2 text-white focus:outline-none focus:border-purple-500"
              value={form.episodes_per_season}
              onChange={(e) => setForm({ ...form, episodes_per_season: parseInt(e.target.value) })}
            />
          </div>
          <div>
            <label className="block text-sm text-gray-400 mb-1">Scenes per Episode (10s each)</label>
            <input
              type="number" min={1} max={20}
              className="w-full bg-[#0f0f14] border border-[#2a2a38] rounded-lg px-3 py-2 text-white focus:outline-none focus:border-purple-500"
              value={form.scenes_per_episode}
              onChange={(e) => setForm({ ...form, scenes_per_episode: parseInt(e.target.value) })}
            />
          </div>
          <div className="md:col-span-2 flex justify-end">
            <button
              type="submit"
              disabled={creating}
              className="bg-purple-600 hover:bg-purple-700 disabled:opacity-50 text-white px-6 py-2 rounded-lg font-medium transition-colors"
            >
              {creating ? "Generating story..." : "Create Show"}
            </button>
          </div>
        </form>
      </div>

      {/* Shows list */}
      {loading ? (
        <p className="text-gray-500">Loading...</p>
      ) : shows.length === 0 ? (
        <p className="text-gray-500 text-center py-12">No shows yet. Create your first one above.</p>
      ) : (
        <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-4">
          {shows.map((show) => {
            const genStatus = GENERATION_STATUS_CONFIG[show.generation_status] ?? GENERATION_STATUS_CONFIG.pending;
            return (
              <div key={show.id} className="bg-[#1a1a24] border border-[#2a2a38] rounded-xl p-5 flex flex-col gap-3">
                <div className="flex items-start justify-between">
                  <div>
                    <h3 className="font-semibold text-white">{show.title}</h3>
                    <span className="text-xs text-purple-400 uppercase tracking-wide">{genreLabel(show.genre)}</span>
                  </div>
                  <button
                    onClick={() => handleDelete(show.id)}
                    className="text-gray-600 hover:text-red-400 transition-colors text-xs"
                  >
                    Delete
                  </button>
                </div>
                <p className="text-sm text-gray-400 line-clamp-3">{show.description}</p>
                <div className="text-xs text-gray-500 flex gap-3">
                  <span>{show.target_seasons}S</span>
                  <span>{show.episodes_per_season}EP</span>
                  <span>{show.scenes_per_episode} scenes/ep</span>
                </div>
                {/* Generation status badge */}
                <span className={`text-xs px-2 py-1 rounded-full self-start font-medium ${genStatus.className}`}>
                  {genStatus.label}
                </span>
                <Link
                  href={`/shows/${show.id}`}
                  className="text-sm text-purple-400 hover:text-purple-300 mt-auto transition-colors"
                >
                  View episodes →
                </Link>
              </div>
            );
          })}
        </div>
      )}
    </div>
  );
}
