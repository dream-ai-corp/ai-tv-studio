"use client";

import { useState, useEffect, useRef } from "react";
import { useParams } from "next/navigation";
import { api, type Show, type Season, type Episode } from "@/lib/api";

const statusColor: Record<string, string> = {
  pending: "text-gray-400",
  generating_story: "text-blue-400",
  generating_prompts: "text-blue-400",
  queued_video: "text-yellow-400",
  generating_video: "text-yellow-400",
  downloading: "text-orange-400",
  compiling: "text-orange-400",
  done: "text-green-400",
  error: "text-red-400",
};

export default function ShowDetailPage() {
  const { id } = useParams<{ id: string }>();
  const showId = parseInt(id);

  const [show, setShow] = useState<Show | null>(null);
  const [seasons, setSeasons] = useState<Season[]>([]);
  const [episodesBySeason, setEpisodesBySeason] = useState<Record<number, Episode[]>>({});
  const [loading, setLoading] = useState(true);
  const [expandedSeason, setExpandedSeason] = useState<number | null>(null);
  const pollRef = useRef<ReturnType<typeof setInterval> | null>(null);

  useEffect(() => {
    const load = async () => {
      try {
        const [showData, seasonsData] = await Promise.all([
          api.shows.get(showId),
          fetch(`${process.env.NEXT_PUBLIC_API_URL || "http://localhost:8020"}/seasons/show/${showId}`)
            .then(r => r.json()) as Promise<Season[]>,
        ]);
        setShow(showData);
        setSeasons(seasonsData);

        // Poll every 3s while story generation is still in progress
        const isGenerating = showData.generation_status === "generating";
        if (isGenerating && !pollRef.current) {
          pollRef.current = setInterval(async () => {
            const [freshShow, freshSeasons] = await Promise.all([
              api.shows.get(showId),
              fetch(`${process.env.NEXT_PUBLIC_API_URL || "http://localhost:8020"}/seasons/show/${showId}`)
                .then(r => r.json()) as Promise<Season[]>,
            ]);
            setShow(freshShow);
            setSeasons(freshSeasons);
            if (freshShow.generation_status !== "generating") {
              clearInterval(pollRef.current!);
              pollRef.current = null;
            }
          }, 3000);
        }
      } finally {
        setLoading(false);
      }
    };
    load();
    return () => {
      if (pollRef.current) clearInterval(pollRef.current);
    };
  }, [showId]);

  const loadEpisodes = async (seasonId: number) => {
    if (episodesBySeason[seasonId]) {
      setExpandedSeason(expandedSeason === seasonId ? null : seasonId);
      return;
    }
    const eps = await api.episodes.listBySeason(seasonId);
    setEpisodesBySeason(prev => ({ ...prev, [seasonId]: eps }));
    setExpandedSeason(seasonId);
  };

  const handleQueueAll = async (episodeId: number) => {
    await api.episodes.queueAll(episodeId);
    alert("All scenes queued for video generation");
  };

  const handleCompile = async (episodeId: number) => {
    await api.episodes.compile(episodeId);
    alert("Compilation started");
  };

  if (loading) return <p className="text-gray-500">Loading...</p>;
  if (!show) return <p className="text-red-400">Show not found</p>;

  return (
    <div>
      <div className="mb-6">
        <a href="/" className="text-sm text-gray-500 hover:text-white transition-colors">← Back to Shows</a>
        <h1 className="text-2xl font-bold text-purple-400 mt-2">{show.title}</h1>
        <p className="text-gray-400 text-sm mt-1">{show.description}</p>
      </div>

      {seasons.length === 0 ? (
        <div className="text-center py-16 text-gray-500">
          {show.generation_status === "generating" ? (
            <>
              <div className="inline-block w-6 h-6 border-2 border-blue-400 border-t-transparent rounded-full animate-spin mb-3" />
              <p className="text-blue-300 font-medium">Generating story...</p>
              <p className="text-sm mt-2">The AI is writing your show. Seasons will appear here automatically.</p>
            </>
          ) : show.generation_status === "error" ? (
            <>
              <p className="text-red-400 font-medium">Story generation failed</p>
              <p className="text-sm mt-2">An error occurred while generating the story. Try deleting and recreating the show.</p>
            </>
          ) : (
            <>
              <p>No seasons yet</p>
              <p className="text-sm mt-2">Seasons will appear here once story generation completes.</p>
            </>
          )}
        </div>
      ) : (
        <div className="space-y-4">
          {seasons.map((season) => (
            <div key={season.id} className="bg-[#1a1a24] border border-[#2a2a38] rounded-xl overflow-hidden">
              <button
                className="w-full px-5 py-4 flex items-center justify-between hover:bg-[#22223a] transition-colors"
                onClick={() => loadEpisodes(season.id)}
              >
                <div className="text-left">
                  <span className="font-semibold">Season {season.number}</span>
                  <p className="text-sm text-gray-400 mt-0.5 line-clamp-1">{season.synopsis}</p>
                </div>
                <span className="text-gray-500 ml-4">{expandedSeason === season.id ? "▲" : "▼"}</span>
              </button>

              {expandedSeason === season.id && (
                <div className="border-t border-[#2a2a38]">
                  {(episodesBySeason[season.id] || []).map((ep) => (
                    <div key={ep.id} className="px-5 py-4 border-b border-[#2a2a38] last:border-0">
                      <div className="flex items-start justify-between">
                        <div>
                          <span className="font-medium text-white">
                            E{ep.number}: {ep.title}
                          </span>
                          <p className="text-sm text-gray-400 mt-1 line-clamp-2">{ep.synopsis}</p>
                        </div>
                        <span className={`text-xs ml-4 flex-shrink-0 ${statusColor[ep.status] || "text-gray-400"}`}>
                          {ep.status}
                        </span>
                      </div>
                      <div className="flex gap-3 mt-3">
                        <a
                          href={`/episodes/${ep.id}`}
                          className="text-xs text-purple-400 hover:text-purple-300 transition-colors"
                        >
                          View scenes →
                        </a>
                        <button
                          onClick={() => handleQueueAll(ep.id)}
                          className="text-xs text-yellow-400 hover:text-yellow-300 transition-colors"
                        >
                          Queue all videos
                        </button>
                        {ep.status === "done" || ep.output_path ? (
                          <a
                            href={`${process.env.NEXT_PUBLIC_API_URL || "http://localhost:8020"}/media/episodes/episode_${ep.id}.mp4`}
                            target="_blank"
                            className="text-xs text-green-400 hover:text-green-300 transition-colors"
                          >
                            Download episode
                          </a>
                        ) : (
                          <button
                            onClick={() => handleCompile(ep.id)}
                            className="text-xs text-orange-400 hover:text-orange-300 transition-colors"
                          >
                            Compile episode
                          </button>
                        )}
                      </div>
                    </div>
                  ))}
                </div>
              )}
            </div>
          ))}
        </div>
      )}
    </div>
  );
}
