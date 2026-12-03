import { useEffect, useState } from 'react'
import { Search, Shield } from 'lucide-react'
import { api } from '../../api'
import { LoadingState, ErrorState, EmptyState } from '../Feedback'
import type { AdminAuditLogEntry } from '../../types/dashboards'

const TARGET_TYPES = [
  '',
  'user',
  'event',
  'event_staff',
  'organizer_application',
  'booking',
  'refund',
  'ticket',
]

export default function AdminAuditLog() {
  const [logs, setLogs] = useState<AdminAuditLogEntry[]>([])
  const [totalCount, setTotalCount] = useState(0)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState<string | null>(null)
  const [search, setSearch] = useState('')
  const [targetType, setTargetType] = useState('')

  useEffect(() => {
    fetchLogs()
  }, [search, targetType])

  const fetchLogs = async () => {
    try {
      setLoading(true)
      const params: Record<string, any> = {}
      if (targetType) params.target_type = targetType
      if (search.trim()) params.search = search.trim()

      const { data } = await api.adminAuditLog(params)
      setLogs(data.results || [])
      setTotalCount(data.count ?? (data.results?.length || 0))
      setError(null)
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to load audit log')
    } finally {
      setLoading(false)
    }
  }

  return (
    <div className="space-y-6">
      <div className="bg-white rounded-lg shadow p-4 space-y-4">
        <div className="relative">
          <Search className="absolute left-3 top-2.5 w-5 h-5 text-gray-400" />
          <input
            type="text"
            placeholder="Search audit logs by actor, action, or target..."
            value={search}
            onChange={(e) => setSearch(e.target.value)}
            className="w-full pl-10 pr-4 py-2 border border-gray-300 rounded-lg focus:outline-none focus:ring-2 focus:ring-blue-500"
          />
        </div>

        <div className="flex gap-2 flex-wrap">
          {TARGET_TYPES.map((type) => (
            <button
              key={type || 'all'}
              onClick={() => setTargetType(type)}
              className={`px-3 py-1.5 rounded-lg text-sm font-medium capitalize ${
                targetType === type
                  ? 'bg-blue-600 text-white'
                  : 'bg-gray-100 text-gray-700 hover:bg-gray-200'
              }`}
            >
              {type ? type.replace('_', ' ') : 'All Targets'}
            </button>
          ))}
        </div>
      </div>

      {error && <ErrorState title="Error" message={error} />}

      {loading ? (
        <LoadingState label="Loading audit log" />
      ) : logs.length === 0 ? (
        <EmptyState
          title="No audit events"
          description="No matching administrative or security actions found."
        />
      ) : (
        <div className="bg-white rounded-lg shadow p-6 space-y-4">
          <div className="flex items-center justify-between border-b border-gray-200 pb-3">
            <div className="flex items-center gap-2">
              <Shield className="w-5 h-5 text-blue-600" />
              <h2 className="text-lg font-semibold text-gray-900">
                Audit Trail (showing {logs.length} of {totalCount})
              </h2>
            </div>
          </div>

          <div className="space-y-3">
            {logs.map((log) => (
              <div key={log.id} className="border-l-4 border-blue-600 bg-gray-50 rounded-r-lg pl-4 pr-4 py-3">
                <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-1">
                  <div>
                    <p className="font-semibold text-gray-900 text-sm capitalize">
                      {log.action.replace(/_/g, ' ')}
                    </p>
                    <p className="text-xs text-gray-600">
                      Actor: <strong>{log.actor}</strong> · Target: <strong>{log.target_type}</strong> #{log.target_id}
                    </p>
                  </div>
                  <span className="text-xs text-gray-500">
                    {new Date(log.timestamp).toLocaleString()}
                  </span>
                </div>

                {log.metadata && Object.keys(log.metadata).length > 0 && (
                  <details className="mt-2">
                    <summary className="text-xs text-blue-700 cursor-pointer hover:underline">
                      View Metadata
                    </summary>
                    <pre className="mt-2 p-2 bg-white border border-gray-200 rounded text-xs overflow-auto max-h-32">
                      {JSON.stringify(log.metadata, null, 2)}
                    </pre>
                  </details>
                )}
              </div>
            ))}
          </div>
        </div>
      )}
    </div>
  )
}
