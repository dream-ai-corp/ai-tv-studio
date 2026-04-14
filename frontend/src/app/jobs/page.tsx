"use client";

import { useState, useEffect } from "react";
import { api, type VideoJob } from "@/lib/api";

const statusColor: Record<string, string> = {
  pending: "bg-gray-700 text-gray-300",
  generating_video: "bg-yellow-900 text-yellow-300",
  downloading: "bg-orange-900 text-orange-300",
  done: "bg-green-900 text-green-300",
  error: "bg-red-900 text-red-300",
};

export default function JobsPage() {
  const [jobs, setJobs] = useState<VideoJob[]>([]);
  const [loading, setLoading] = useState(true);

  const load = async () => {
    const data = await api.jobs.list();
    setJobs(data.sort((a, b) => b.id - a.id));
    setLoading(false);
  };

  useEffect(() => {
    load();
    const interval = setInterval(load, 10000);
    return () => clearInterval(interval);
  }, []);

  return (
    <div>
      <div className="flex items-center justify-between mb-6">
        <h1 className="text-2xl font-bold text-purple-400">Video Jobs</h1>
        <button
          onClick={load}
          className="text-sm text-gray-400 hover:text-white transition-colors"
        >
          Refresh
        </button>
      </div>

      {loading ? (
        <p className="text-gray-500">Loading...</p>
      ) : jobs.length === 0 ? (
        <p className="text-gray-500 text-center py-12">No video jobs yet. Queue scenes from a show.</p>
      ) : (
        <div className="overflow-x-auto">
          <table className="w-full text-sm">
            <thead>
              <tr className="text-left text-gray-500 border-b border-[#2a2a38]">
                <th className="pb-3 pr-4">Job</th>
                <th className="pb-3 pr-4">Scene</th>
                <th className="pb-3 pr-4">Service</th>
                <th className="pb-3 pr-4">External ID</th>
                <th className="pb-3 pr-4">Status</th>
                <th className="pb-3">Error</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-[#2a2a38]">
              {jobs.map((job) => (
                <tr key={job.id} className="hover:bg-[#1a1a24] transition-colors">
                  <td className="py-3 pr-4 text-gray-300">#{job.id}</td>
                  <td className="py-3 pr-4 text-gray-300">#{job.scene_id}</td>
                  <td className="py-3 pr-4 text-gray-400">{job.service}</td>
                  <td className="py-3 pr-4 text-gray-500 font-mono text-xs">
                    {job.external_id || "—"}
                  </td>
                  <td className="py-3 pr-4">
                    <span className={`px-2 py-0.5 rounded-full text-xs font-medium ${statusColor[job.status] || "bg-gray-700 text-gray-300"}`}>
                      {job.status}
                    </span>
                  </td>
                  <td className="py-3 text-red-400 text-xs max-w-xs truncate">
                    {job.error_message || ""}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </div>
  );
}
