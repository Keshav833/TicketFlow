import { useEffect, useState } from 'react'
import { LoadingState, ErrorState } from '../Feedback'
import { Calendar, DollarSign, TrendingUp } from 'lucide-react'
import type { PaymentAnalytics } from '../../types/dashboards'

export default function AdminPaymentAnalytics() {
  const [analytics, setAnalytics] = useState<PaymentAnalytics | null>(null)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState<string | null>(null)
  const [days, setDays] = useState(30)

  useEffect(() => {
    fetchAnalytics(days)
  }, [days])

  const fetchAnalytics = async (daysBack: number) => {
    try {
      setLoading(true)
      const response = await fetch(`/api/admin/analytics/payments/?days=${daysBack}`, {
        headers: { 'Authorization': `Bearer ${localStorage.getItem('access_token')}` },
      })
      if (!response.ok) throw new Error('Failed to load payment analytics')
      const data = await response.json()
      setAnalytics(data)
      setError(null)
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to load payment analytics')
    } finally {
      setLoading(false)
    }
  }

  if (error) return <ErrorState title="Error" message={error} />
  if (loading) return <LoadingState label="Loading payment analytics" />
  if (!analytics) return <ErrorState title="No Data" message="No payment analytics available" />

  return (
    <div className="space-y-6">
      {/* Time Period Selector */}
      <div className="bg-white rounded-lg shadow p-4">
        <div className="flex gap-4">
          {[7, 30, 90].map((d) => (
            <button
              key={d}
              onClick={() => setDays(d)}
              className={`px-4 py-2 rounded-lg font-medium ${
                days === d
                  ? 'bg-blue-600 text-white'
                  : 'bg-gray-100 text-gray-700 hover:bg-gray-200'
              }`}
            >
              Last {d} days
            </button>
          ))}
        </div>
      </div>

      {/* Summary Cards */}
      <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-4">
        <AnalyticsCard
          label="Total Revenue"
          value={`$${analytics.summary.total_revenue}`}
          icon={<DollarSign className="w-6 h-6 text-green-600" />}
          color="green"
        />
        <AnalyticsCard
          label="Pending Amount"
          value={`$${analytics.summary.pending_amount}`}
          icon={<Calendar className="w-6 h-6 text-yellow-600" />}
          color="yellow"
        />
        <AnalyticsCard
          label="Transactions"
          value={analytics.summary.total_transactions}
          icon={<TrendingUp className="w-6 h-6 text-blue-600" />}
          color="blue"
        />
      </div>

      {/* Breakdown Tables */}
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        {/* By Status */}
        <div className="bg-white rounded-lg shadow p-6">
          <h3 className="font-semibold text-gray-900 mb-4">By Status</h3>
          <div className="overflow-x-auto">
            <table className="w-full text-sm">
              <thead className="bg-gray-50">
                <tr>
                  <th className="px-4 py-2 text-left text-gray-600 font-medium">Status</th>
                  <th className="px-4 py-2 text-right text-gray-600 font-medium">Count</th>
                  <th className="px-4 py-2 text-right text-gray-600 font-medium">Amount</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-gray-200">
                {analytics.by_status.map((item) => (
                  <tr key={item.status} className="hover:bg-gray-50">
                    <td className="px-4 py-3">
                      <StatusBadge status={item.status} />
                    </td>
                    <td className="px-4 py-3 text-right text-gray-900 font-medium">{item.count}</td>
                    <td className="px-4 py-3 text-right text-gray-900 font-medium">${item.total}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>

        {/* By Provider */}
        <div className="bg-white rounded-lg shadow p-6">
          <h3 className="font-semibold text-gray-900 mb-4">By Provider</h3>
          <div className="overflow-x-auto">
            <table className="w-full text-sm">
              <thead className="bg-gray-50">
                <tr>
                  <th className="px-4 py-2 text-left text-gray-600 font-medium">Provider</th>
                  <th className="px-4 py-2 text-right text-gray-600 font-medium">Count</th>
                  <th className="px-4 py-2 text-right text-gray-600 font-medium">Amount</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-gray-200">
                {analytics.by_provider.map((item) => (
                  <tr key={item.provider} className="hover:bg-gray-50">
                    <td className="px-4 py-3 font-medium text-gray-900">{item.provider}</td>
                    <td className="px-4 py-3 text-right text-gray-900 font-medium">{item.count}</td>
                    <td className="px-4 py-3 text-right text-gray-900 font-medium">${item.total}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      </div>

      {/* Daily Revenue Trend */}
      <div className="bg-white rounded-lg shadow p-6">
        <h3 className="font-semibold text-gray-900 mb-4">Daily Revenue Trend</h3>
        {analytics.daily_revenue.length > 0 ? (
          <div className="overflow-x-auto">
            <table className="w-full text-sm">
              <thead className="bg-gray-50">
                <tr>
                  <th className="px-4 py-2 text-left text-gray-600 font-medium">Date</th>
                  <th className="px-4 py-2 text-right text-gray-600 font-medium">Transactions</th>
                  <th className="px-4 py-2 text-right text-gray-600 font-medium">Revenue</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-gray-200">
                {analytics.daily_revenue.map((item) => (
                  <tr key={item.date} className="hover:bg-gray-50">
                    <td className="px-4 py-3 text-gray-900 font-medium">{new Date(item.date).toLocaleDateString()}</td>
                    <td className="px-4 py-3 text-right text-gray-900">{item.count}</td>
                    <td className="px-4 py-3 text-right text-gray-900 font-medium">${item.total}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        ) : (
          <p className="text-gray-500 text-sm">No revenue data for this period</p>
        )}
      </div>
    </div>
  )
}

function AnalyticsCard({
  label,
  value,
  icon,
  color,
}: {
  label: string
  value: string | number
  icon: React.ReactNode
  color: 'green' | 'yellow' | 'blue'
}) {
  const bgColors = {
    green: 'bg-green-50',
    yellow: 'bg-yellow-50',
    blue: 'bg-blue-50',
  }

  return (
    <div className={`${bgColors[color]} rounded-lg shadow p-6`}>
      <div className="flex items-start justify-between">
        <div>
          <p className="text-gray-600 text-sm font-medium mb-2">{label}</p>
          <p className="text-2xl font-bold text-gray-900">{value}</p>
        </div>
        <div>{icon}</div>
      </div>
    </div>
  )
}

function StatusBadge({ status }: { status: string }) {
  const colors: Record<string, string> = {
    completed: 'bg-green-100 text-green-800',
    pending: 'bg-yellow-100 text-yellow-800',
    failed: 'bg-red-100 text-red-800',
  }

  return (
    <span className={`px-3 py-1 rounded-full text-xs font-semibold ${colors[status] || 'bg-gray-100 text-gray-800'}`}>
      {status}
    </span>
  )
}
