import { useEffect, useState } from 'react'
import { useAuth } from '../../auth/AuthProvider'
import { LoadingState, ErrorState } from '../../components/Feedback'
import {
  Users,
  TrendingUp,
  AlertCircle,
  Activity,
  Building2,
  Calendar,
  BookOpen,
  Ticket,
  UserCheck,
  Shield,
} from 'lucide-react'
import type { SystemHealth } from '../../types/dashboards'
import AdminUserManagement from '../../components/dashboards/AdminUserManagement'
import AdminPaymentAnalytics from '../../components/dashboards/AdminPaymentAnalytics'
import AdminRefundTracking from '../../components/dashboards/AdminRefundTracking'
import AdminOrganizerApplications from '../../components/dashboards/AdminOrganizerApplications'
import AdminEventManagement from '../../components/dashboards/AdminEventManagement'
import AdminBookingManagement from '../../components/dashboards/AdminBookingManagement'
import AdminTicketManagement from '../../components/dashboards/AdminTicketManagement'
import AdminStaffAssignments from '../../components/dashboards/AdminStaffAssignments'
import AdminAuditLog from '../../components/dashboards/AdminAuditLog'
import { api } from '../../api'

type TabType =
  | 'health'
  | 'users'
  | 'applications'
  | 'events'
  | 'bookings'
  | 'tickets'
  | 'staff'
  | 'payments'
  | 'refunds'
  | 'audit'

export default function AdminDashboard() {
  const { user } = useAuth()
  const [activeTab, setActiveTab] = useState<TabType>('health')
  const [health, setHealth] = useState<SystemHealth | null>(null)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState<string | null>(null)

  useEffect(() => {
    if (user?.role !== 'admin') {
      setError('You do not have permission to access the admin dashboard')
      setLoading(false)
      return
    }

    fetchSystemHealth()
  }, [user])

  const fetchSystemHealth = async () => {
    try {
      setLoading(true)
      const { data } = await api.adminSystemHealth()
      setHealth(data)
      setError(null)
    } catch (err) {
      setError(err instanceof Error ? err.message : 'An error occurred')
    } finally {
      setLoading(false)
    }
  }

  if (!user || user.role !== 'admin') {
    return (
      <div className="min-h-screen flex items-center justify-center">
        <ErrorState
          title="Access Denied"
          message="You must be an administrator to access this dashboard"
        />
      </div>
    )
  }

  return (
    <main className="min-h-screen bg-gray-50 py-8">
      <div className="max-w-7xl mx-auto px-4">
        {/* Header */}
        <div className="mb-8">
          <h1 className="text-3xl font-bold text-gray-900">Admin Dashboard</h1>
          <p className="text-gray-600 mt-2">Platform management and analytics</p>
        </div>

        {/* Tabs */}
        <div className="flex flex-wrap gap-2 mb-6 border-b border-gray-200">
          {(
            [
              { id: 'health' as TabType, label: 'System Health', icon: Activity },
              { id: 'users' as TabType, label: 'Users & Roles', icon: Users },
              { id: 'applications' as TabType, label: 'Organizer Applications', icon: Building2 },
              { id: 'events' as TabType, label: 'All Events', icon: Calendar },
              { id: 'bookings' as TabType, label: 'All Bookings', icon: BookOpen },
              { id: 'tickets' as TabType, label: 'All Tickets', icon: Ticket },
              { id: 'staff' as TabType, label: 'Staff Assignments', icon: UserCheck },
              { id: 'payments' as TabType, label: 'Payments', icon: TrendingUp },
              { id: 'refunds' as TabType, label: 'Refunds', icon: AlertCircle },
              { id: 'audit' as TabType, label: 'Audit Log', icon: Shield },
            ] as const
          ).map(({ id, label, icon: Icon }) => (
            <button
              key={id}
              onClick={() => setActiveTab(id)}
              className={`px-4 py-2 font-medium flex items-center gap-2 border-b-2 -mb-0.5 text-sm ${
                activeTab === id
                  ? 'text-blue-600 border-blue-600'
                  : 'text-gray-600 border-transparent hover:text-gray-900'
              }`}
            >
              <Icon className="w-4 h-4" />
              {label}
            </button>
          ))}
        </div>

        {/* Content */}
        <div className="mt-6">
          {error && <ErrorState title="Error" message={error} />}
          {loading && activeTab === 'health' ? (
            <LoadingState label="Loading system health" />
          ) : (
            <>
              {activeTab === 'health' && health && <SystemHealthView data={health} />}
              {activeTab === 'users' && <AdminUserManagement />}
              {activeTab === 'applications' && <AdminOrganizerApplications />}
              {activeTab === 'events' && <AdminEventManagement />}
              {activeTab === 'bookings' && <AdminBookingManagement />}
              {activeTab === 'tickets' && <AdminTicketManagement />}
              {activeTab === 'staff' && <AdminStaffAssignments />}
              {activeTab === 'payments' && <AdminPaymentAnalytics />}
              {activeTab === 'refunds' && <AdminRefundTracking />}
              {activeTab === 'audit' && <AdminAuditLog />}
            </>
          )}
        </div>
      </div>
    </main>
  )
}

function SystemHealthView({ data }: { data: SystemHealth }) {
  return (
    <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-6">
      {/* Users Card */}
      <HealthCard
        title="Users"
        stats={[
          { label: 'Total', value: data.users.total },
          { label: 'New (30d)', value: data.users.new_30d },
          { label: 'Active (7d)', value: data.users.active_7d },
        ]}
      />

      {/* Events Card */}
      <HealthCard
        title="Events"
        stats={[
          { label: 'Total', value: data.events.total },
          { label: 'Upcoming', value: data.events.upcoming },
          { label: 'Created (30d)', value: data.events.created_30d },
        ]}
      />

      {/* Bookings Card */}
      <HealthCard
        title="Bookings"
        stats={[
          { label: 'Total', value: data.bookings.total },
          { label: 'Created (30d)', value: data.bookings.created_30d },
          { label: 'Revenue (30d)', value: `$${data.bookings.revenue_30d}` },
        ]}
      />

      {/* Organizers Card */}
      <HealthCard
        title="Organizers"
        stats={[
          { label: 'Total', value: data.organizers.total },
          { label: 'Verified', value: data.organizers.verified },
          { label: 'Unverified', value: data.organizers.unverified },
        ]}
      />

      {/* Staff Card */}
      <HealthCard
        title="Staff"
        stats={[
          { label: 'Total', value: data.staff.total },
          { label: 'Active Assignments', value: data.staff.active_assignments },
        ]}
      />

      {/* Role Breakdown */}
      <div className="bg-white rounded-lg shadow p-6">
        <h3 className="font-semibold text-gray-900 mb-4">Users by Role</h3>
        <div className="space-y-3">
          {Object.entries(data.users.by_role).map(([role, count]) => (
            <div key={role} className="flex justify-between items-center">
              <span className="text-gray-600">{role}</span>
              <span className="font-semibold text-gray-900">{count}</span>
            </div>
          ))}
        </div>
      </div>
    </div>
  )
}

function HealthCard({ title, stats }: { title: string; stats: Array<{ label: string; value: string | number }> }) {
  return (
    <div className="bg-white rounded-lg shadow p-6">
      <h3 className="font-semibold text-gray-900 mb-4">{title}</h3>
      <div className="space-y-3">
        {stats.map(({ label, value }) => (
          <div key={label} className="flex justify-between items-center">
            <span className="text-gray-600">{label}</span>
            <span className="font-semibold text-gray-900">{value}</span>
          </div>
        ))}
      </div>
    </div>
  )
}
