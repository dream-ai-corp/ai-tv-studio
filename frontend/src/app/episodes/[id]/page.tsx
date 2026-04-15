"use client";

import { useState, useEffect, useCallback } from "react";
import { useParams } from "next/navigation";
import { api, type Episode, type Scene, type JobStatus } from "@/lib/api";

const STATUS_COLOR: Record<JobStatus, string> = {
  pending: "text-gray-400",
  generating_story: "text-blue-400",
  generating_prompts: "text-blue-400",
  queued_video: "text-yellow-400",
  generating_video: "text-yellow-400 animate-pulse",
  downloading: "text-orange-400 animate-pulse",
  compiling: "text-orange-400",
  done: "text-green-400",
  error: "text-red-400",
};

const STATUS_LABEL: Record<JobStatus, string> = {
  pending: "Pending",
  generating_story: "Generating story",
  generating_prompts: "Generating prompts",
  queued_video: "Queued",
  generating_video: "Generating video",
  downloading: "Downloading",
  compiling: "Compiling",
  done: "Done",
  error: "Error",
};

export default function EpisodeDetailPage() {
  const { id } = useParams<{ id: string }>();
  const episodeId = parseInt(id);

  const [episode, setEpisode] = useState<Episode | null>(null);
  const [scenes, setScenes] = useState<Scene[]>([]);
  const [loading, setLoading] = useState(true);
  const [editingPrompt, setEditingPrompt] = useState<number | null>(null);
  const [promptDraft, setPromptDraft] = useState("");
  const [queueing, setQueueing] = useState(false);
  const [savingPrompt, setSavingPrompt] = useState(false);

  const load = useCallback(async () => {
    try {
      const [ep, sc] = await Promise.all([
        api.episodes.get(episodeId),
        api.scenes.listByEpisode(episodeId),
      ]);
      setEpisode(ep);
      setScenes(sc);
    } finally {
      setLoading(false);
    }
  }, [episodeId]);

  useEffect(() => {
    load();
  }, [load]);

  const handleQueueAll = async () => {
    setQueueing(true);
    try {
      await api.episodes.queueAll(episodeId);
      await load();
    } finally {
      setQueueing(false);
    }
  };

  const handleQueueScene = async (sceneId: number) => {
    await api.scenes.queueVideo(sceneId);
    await load();
  };

  const startEditPrompt = (scene: Scene) => {
    setEditingPrompt(scene.id);
    setPromptDraft(scene.video_prompt);
  };

  const savePrompt = async (sceneId: number) => {
    setSavingPrompt(true);
    try {
      await api.scenes.updatePrompt(sceneId, promptDraft);
      setEditingPrompt(null);
      await load();
    } finally {
      setSavingPrompt(false);
    }
  };

  const doneCount = scenes.filter((s) => s.status === "done").length;
  const errorCount = scenes.filter((s) => s.status === "error").length;
  const queuedCount = scenes.filter(
    (s) => s.status === "queued_video" || s.status === "generating_video"
  ).length;

  if (loading) return <p className="text-gray-500">Loading...</p>;
  if (!episode) return <p className="text-red-400">Episode not found</p>;

  return (
    <div>
      {/* Breadcrumb */}
      <div className="mb-6 text-sm text-gray-500 flex gap-2 items-center">
        <a href="/" className="hover:text-white transition-colors">Shows</a>
        <span>›</span>
        <a
          href={`/shows/${episode.season_id}`}
          className="hover:text-white transition-colors"
        >
          Show
        </a>
        <span>›</span>
        <span className="text-gray-300">E{episode.number}: {episode.title}</span>
      </div>

      {/* Episode header */}
      <div className="bg-[#1a1a24] border border-[#2a2a38] rounded-xl p-6 mb-6">
        <div className="flex items-start justify-between gap-4">
          <div>
            <h1 className="text-2xl font-bold text-purple-400">
              E{episode.number}: {episode.title}
            </h1>
            <p className="text-gray-400 text-sm mt-1">{episode.synopsis}</p>
          </div>
          <span
            className={`text-sm flex-shrink-0 font-medium ${STATUS_COLOR[episode.status] || "text-gray-400"}`}
          >
            {STATUS_LABEL[episode.status] || episode.status}
          </span>
        </div>

        {/* Progress bar */}
        {scenes.length > 0 && (
          <div className="mt-4">
            <div className="flex justify-between text-xs text-gray-500 mb-1">
              <span>{doneCount}/{scenes.length} scenes done</span>
              <span className="flex gap-3">
                {queuedCount > 0 && (
                  <span className="text-yellow-400">{queuedCount} in queue</span>
                )}
                {errorCount > 0 && (
                  <span className="text-red-400">{errorCount} errors</span>
                )}
              </span>
            </div>
            <div className="w-full bg-[#0f0f14] rounded-full h-2">
              <div
                className="bg-purple-600 h-2 rounded-full transition-all"
                style={{ width: `${(doneCount / scenes.length) * 100}%` }}
              />
            </div>
          </div>
        )}

        {/* Actions */}
        <div className="flex gap-3 mt-4 flex-wrap">
          <button
            onClick={handleQueueAll}
            disabled={queueing}
            className="text-sm bg-yellow-600 hover:bg-yellow-700 disabled:opacity-50 text-white px-4 py-2 rounded-lg font-medium transition-colors"
          >
            {queueing ? "Queueing..." : "Queue all scenes"}
          </button>
          {episode.output_path ? (
            <a
              href={`${process.env.NEXT_PUBLIC_API_URL || "http://localhost:8020"}/media/episodes/episode_${episode.id}.mp4`}
              target="_blank"
              rel="noreferrer"
              className="text-sm bg-green-700 hover:bg-green-800 text-white px-4 py-2 rounded-lg font-medium transition-colors"
            >
              Download episode
            </a>
          ) : (
            <button
              onClick={async () => {
                await api.episodes.compile(episodeId);
                await load();
              }}
              className="text-sm bg-orange-700 hover:bg-orange-800 text-white px-4 py-2 rounded-lg font-medium transition-colors"
            >
              Compile episode
            </button>
          )}
        </div>
      </div>

      {/* Scenes list */}
      <h2 className="text-lg font-semibold text-gray-200 mb-3">
        Scenes ({scenes.length})
      </h2>

      {scenes.length === 0 ? (
        <p className="text-gray-500 text-center py-12">
          No scenes yet — story generation may still be in progress.
        </p>
      ) : (
        <div className="space-y-3">
          {scenes.map((scene) => (
            <div
              key={scene.id}
              className="bg-[#1a1a24] border border-[#2a2a38] rounded-xl p-5"
            >
              <div className="flex items-start justify-between gap-4">
                <div className="flex-1 min-w-0">
                  <div className="flex items-center gap-3 mb-2">
                    <span className="text-xs font-mono text-purple-400 bg-purple-900/30 px-2 py-0.5 rounded">
                      Scene {scene.number}
                    </span>
                    <span
                      className={`text-xs ${STATUS_COLOR[scene.status] || "text-gray-400"}`}
                    >
                      {STATUS_LABEL[scene.status] || scene.status}
                    </span>
                    <span className="text-xs text-gray-600">
                      {scene.duration_seconds}s
                    </span>
                  </div>

                  {/* Scene description */}
                  <p className="text-sm text-gray-300 mb-3">{scene.description}</p>

                  {/* Video prompt — editable */}
                  {editingPrompt === scene.id ? (
                    <div className="mt-2">
                      <label className="text-xs text-gray-500 mb-1 block">
                        Video prompt
                      </label>
                      <textarea
                        className="w-full bg-[#0f0f14] border border-purple-500 rounded-lg px-3 py-2 text-sm text-white focus:outline-none resize-none"
                        rows={3}
                        value={promptDraft}
                        onChange={(e) => setPromptDraft(e.target.value)}
                      />
                      <div className="flex gap-2 mt-2">
                        <button
                          onClick={() => savePrompt(scene.id)}
                          disabled={savingPrompt}
                          className="text-xs bg-purple-600 hover:bg-purple-700 disabled:opacity-50 text-white px-3 py-1.5 rounded-lg transition-colors"
                        >
                          {savingPrompt ? "Saving..." : "Save"}
                        </button>
                        <button
                          onClick={() => setEditingPrompt(null)}
                          className="text-xs text-gray-400 hover:text-white px-3 py-1.5 rounded-lg transition-colors"
                        >
                          Cancel
                        </button>
                      </div>
                    </div>
                  ) : (
                    <div className="mt-2">
                      <div className="text-xs text-gray-500 mb-1">Video prompt</div>
                      <p className="text-xs text-gray-400 italic leading-relaxed">
                        {scene.video_prompt || (
                          <span className="text-gray-600">No prompt yet</span>
                        )}
                      </p>
                      <button
                        onClick={() => startEditPrompt(scene)}
                        className="text-xs text-purple-400 hover:text-purple-300 mt-1 transition-colors"
                      >
                        Edit prompt
                      </button>
                    </div>
                  )}

                  {/* Clip preview */}
                  {scene.clip_path && (
                    <div className="mt-3">
                      <video
                        src={`${process.env.NEXT_PUBLIC_API_URL || "http://localhost:8020"}/media/${scene.clip_path}`}
                        controls
                        className="max-w-sm rounded-lg border border-[#2a2a38]"
                      />
                    </div>
                  )}
                </div>

                {/* Queue button */}
                <button
                  onClick={() => handleQueueScene(scene.id)}
                  disabled={
                    !scene.video_prompt ||
                    scene.status === "queued_video" ||
                    scene.status === "generating_video" ||
                    scene.status === "done"
                  }
                  className="flex-shrink-0 text-xs bg-[#2a2a38] hover:bg-[#33334a] disabled:opacity-40 disabled:cursor-not-allowed text-yellow-400 px-3 py-1.5 rounded-lg transition-colors"
                >
                  Queue video
                </button>
              </div>
            </div>
          ))}
        </div>
      )}
    </div>
  );
}
