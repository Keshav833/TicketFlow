import { useEffect, useState } from 'react'
import { LoadingState, ErrorState } from '../Feedback'
import { AlertTriangle, CheckCircle } from 'lucide-react'
import type { RefundTracking, RefundRecord } from '../../types/dashboards'
import { api } from '../../api'

export default function AdminRefundTracking() {
  const [data, setData] = useState<RefundTracking | null>(null)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState<string | null>(null)
  const [statusFilter, setStatusFilter] = useState<string>('')

  useEffect(() => {
    fetchRefunds()
  }, [statusFilter])

  const fetchRefunds = async () => {
    try {
      setLoading(true)
      const params: Record<string, string> = { page_size: '50' }
      if (statusFilter) params.status = statusFilter

      const { data: apiData } = await api.adminRefundTracking(params)
      setData(apiData)
      setError(null)
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to load refunds')
    } finally {
      setLoading(false)
    }
  }

  if (error) return <ErrorState title="Error" message={error} />
  if (loading) return <LoadingState label="Loading refunds" />
  if (!data) return <ErrorState title="No Data" message="No refund data available" />

  return (
    <div className="space-y-6">
      {/* Summary Cards */}
      <div className="grid grid-cols-2 md:grid-cols-4 gap-4">
        <SummaryCard label="Total Refunds" value={data.summary.total_refunds} />
        <SummaryCard label="Pending" value={data.summary.pending_refunds} highlight="yellow" />
        <SummaryCard label="Completed" value={data.summary.completed_refunds} highlight="green" />
        <SummaryCard label="Failed" value={data.summary.failed_refunds} highlight="red" />
      </div>

      {/* Amount Summary */}
      <div className="grid grid-cols-1 md:grid-cols-2 gap-6">
        <div className="bg-white rounded-lg shadow p-6">
          <p className="text-gray-600 text-sm mb-2">Total Refund Amount</p>
          <p className="text-3xl font-bold text-gray-900">${data.summary.total_amount}</p>
        </div>
        <div className="bg-yellow-50 rounded-lg shadow p-6">
          <p className="text-gray-600 text-sm mb-2">Pending Amount</p>
          <p className="text-3xl font-bold text-yellow-900">${data.summary.pending_amount}</p>
        </div>
      </div>

      {/* Filter */}
      <div className="bg-white rounded-lg shadow p-4">
        <label className="block text-sm font-semibold text-gray-900 mb-3">Filter by Status</label>
        <div className="flex gap-2 flex-wrap">
          {['', 'pending', 'submitted', 'processed', 'failed'].map((status) => (
            <button
              key={status}
              onClick={() => setStatusFilter(status)}
              className={`px-4 py-2 rounded-lg font-medium capitalize ${
                statusFilter === status
                  ? 'bg-blue-600 text-white'
                  : 'bg-gray-100 text-gray-700 hover:bg-gray-200'
              }`}
            >
              {status || 'All'}
            </button>
          ))}
        </div>
      </div>

      {/* Refunds Table */}
      <div className="bg-white rounded-lg shadow overflow-hidden">
        <div className="overflow-x-auto">
          <table className="w-full">
            <thead className="bg-gray-50 border-b border-gray-200">
              <tr>
                <th className="px-6 py-3 text-left text-sm font-semibold text-gray-900">Refund ID</th>
                <th className="px-6 py-3 text-left text-sm font-semibold text-gray-900">Customer</th>
                <th className="px-6 py-3 text-left text-sm font-semibold text-gray-900">Amount</th>
                <th className="px-6 py-3 text-left text-sm font-semibold text-gray-900">Status</th>
                <th className="px-6 py-3 text-left text-sm font-semibold text-gray-900">Reason</th>
                <th className="px-6 py-3 text-left text-sm font-semibold text-gray-900">Created</th>
                <th className="px-6 py-3 text-right text-sm font-semibold text-gray-900">Actions</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-gray-200">
              {data.refunds.map((refund) => (
                <RefundRow key={refund.id} refund={refund} onUpdated={fetchRefunds} />
              ))}
            </tbody>
          </table>
        </div>
      </div>
    </div>
  )
}

function RefundRow({ refund, onUpdated }: { refund: RefundRecord; onUpdated: () => void }) {
  const [updating, setUpdating] = useState(false)

  const handleStatusUpdate = async (newStatus: 'submitted' | 'failed') => {
    try {
      setUpdating(true)
      await api.adminUpdateRefundStatus(
        refund.id,
        newStatus,
        newStatus === 'failed' ? 'Rejected by admin' : 'Approved by admin',
      )
      onUpdated()
    } finally {
      setUpdating(false)
    }
  }

  return (
    <tr className="hover:bg-gray-50">
      <td className="px-6 py-4 text-sm font-mono text-gray-900">
        #{refund.id}
        <span className="block text-xs text-gray-500">Booking #{refund.booking_id}</span>
      </td>
      <td className="px-6 py-4 text-sm text-gray-900">{refund.customer}</td>
      <td className="px-6 py-4 text-sm font-semibold text-gray-900">${refund.amount}</td>
      <td className="px-6 py-4">
        <StatusBadge status={refund.status} />
      </td>
      <td className="px-6 py-4 text-sm text-gray-600">
        <div className="max-w-xs truncate">{refund.reason || refund.failed_reason || '—'}</div>
      </td>
      <td className="px-6 py-4 text-sm text-gray-600">{new Date(refund.created_at).toLocaleDateString()}</td>
      <td className="px-6 py-4 text-right">
        {refund.status === 'pending' && (
          <div className="inline-flex gap-2">
            <button
              disabled={updating}
              onClick={() => handleStatusUpdate('submitted')}
              className="px-2.5 py-1 bg-blue-50 text-blue-700 rounded text-xs font-medium hover:bg-blue-100 disabled:opacity-50"
            >
              Submit
            </button>
            <button
              disabled={updating}
              onClick={() => handleStatusUpdate('failed')}
              className="px-2.5 py-1 bg-red-50 text-red-700 rounded text-xs font-medium hover:bg-red-100 disabled:opacity-50"
            >
              Reject
            </button>
          </div>
        )}
      </td>
    </tr>
  )
}

function SummaryCard({
  label,
  value,
  highlight,
}: {
  label: string
  value: number
  highlight?: 'yellow' | 'green' | 'red'
}) {
  const bgColors = {
    yellow: 'bg-yellow-50',
    green: 'bg-green-50',
    red: 'bg-red-50',
  }
  const textColors = {
    yellow: 'text-yellow-900',
    green: 'text-green-900',
    red: 'text-red-900',
  }

  const bg = highlight ? bgColors[highlight] : 'bg-white'
  const text = highlight ? textColors[highlight] : 'text-gray-900'

  return (
    <div className={`${bg} rounded-lg shadow p-4`}>
      <p className="text-gray-600 text-xs font-medium mb-1">{label}</p>
      <p className={`text-2xl font-bold ${text}`}>{value}</p>
    </div>
  )
}

function StatusBadge({ status }: { status: string }) {
  const colors: Record<string, string> = {
    pending: 'bg-yellow-100 text-yellow-800',
    submitted: 'bg-blue-100 text-blue-800',
    approved: 'bg-blue-100 text-blue-800',
    processed: 'bg-green-100 text-green-800',
    completed: 'bg-green-100 text-green-800',
    failed: 'bg-red-100 text-red-800',
  }

  return (
    <span className={`px-3 py-1 rounded-full text-xs font-semibold ${colors[status] || colors.pending}`}>
      {status}
    </span>
  )
}
