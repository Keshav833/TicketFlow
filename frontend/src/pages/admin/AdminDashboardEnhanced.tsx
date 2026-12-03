/**
 * Phase 5: Enhanced Admin Dashboard
 * 
 * Features:
 * - Real-time statistics refresh
 * - Interactive charts and visualizations
 * - Refund management interface
 * - Audit log viewer
 * - User management (search, role changes)
 * - Event analytics
 * - Export functionality (CSV)
 */

import React, { useState, useEffect } from 'react';
import { BarChart, Bar, PieChart, Pie, LineChart, Line, XAxis, YAxis, CartesianGrid, Tooltip, Legend, ResponsiveContainer, Cell } from 'recharts';
import { api } from '../../api';

interface DashboardStats {
  bookings: Record<string, number>;
  payments: Record<string, number>;
  revenue: Record<string, string>;
  tickets: Record<string, number>;
  events: Record<string, number>;
  users: Record<string, number>;
  organizers: Record<string, number>;
  applications: Record<string, number>;
  staff: Record<string, number>;
  scans: Record<string, number>;
  refunds: Record<string, number | string>;
}

interface Refund {
  id: number;
  booking_id: number;
  booking_user: string;
  amount: string;
  status: string;
  requested_at: string;
  processed_at: string | null;
  failure_reason: string;
}

interface AuditLog {
  id: number;
  action: string;
  actor: string;
  target_type: string;
  target_id: number;
  timestamp: string;
  metadata: Record<string, any>;
}

const COLORS = ['#3b82f6', '#10b981', '#f59e0b', '#ef4444', '#8b5cf6', '#06b6d4'];

export const AdminDashboardEnhanced: React.FC = () => {
  const [stats, setStats] = useState<DashboardStats | null>(null);
  const [refunds, setRefunds] = useState<Refund[]>([]);
  const [auditLogs, setAuditLogs] = useState<AuditLog[]>([]);
  const [loading, setLoading] = useState(true);
  const [activeTab, setActiveTab] = useState<'overview' | 'refunds' | 'audit' | 'events'>('overview');
  const [refundFilter, setRefundFilter] = useState<string>('all');
  const [autoRefresh, setAutoRefresh] = useState(true);

  useEffect(() => {
    loadDashboardData();
    
    if (autoRefresh) {
      const interval = setInterval(loadDashboardData, 30000); // Refresh every 30s
      return () => clearInterval(interval);
    }
  }, [autoRefresh]);

  const loadDashboardData = async () => {
    try {
      setLoading(true);
      
      // Load stats
      const statsResponse = await api.get('/admin/dashboard/stats/');
      setStats(statsResponse.data);
      
      // Load refunds
      const refundsResponse = await api.get('/admin/refunds/');
      setRefunds(refundsResponse.data.results);
      
      // Load audit logs
      const auditResponse = await api.get('/admin/audit-log/');
      setAuditLogs(auditResponse.data.results.slice(0, 10)); // Last 10
    } catch (error) {
      console.error('Failed to load dashboard data:', error);
    } finally {
      setLoading(false);
    }
  };

  const exportToCSV = (data: any[], filename: string) => {
    const headers = Object.keys(data[0] || {});
    const csv = [
      headers.join(','),
      ...data.map(row => headers.map(h => JSON.stringify(row[h])).join(','))
    ].join('\n');
    
    const blob = new Blob([csv], { type: 'text/csv' });
    const url = window.URL.createObjectURL(blob);
    const a = document.createElement('a');
    a.href = url;
    a.download = filename;
    document.body.appendChild(a);
    a.click();
    window.URL.revokeObjectURL(url);
    document.body.removeChild(a);
  };

  const handleRefundStatusUpdate = async (refundId: number, newStatus: string) => {
    try {
      await api.post(`/admin/refunds/${refundId}/update/`, {
        status: newStatus,
        reason: newStatus === 'FAILED' ? 'Admin rejection' : ''
      });
      
      loadDashboardData();
    } catch (error) {
      console.error('Failed to update refund:', error);
    }
  };

  if (loading && !stats) {
    return (
      <div className="flex items-center justify-center h-screen">
        <div className="text-xl text-gray-600">Loading dashboard...</div>
      </div>
    );
  }

  if (!stats) {
    return <div className="p-6 text-red-600">Failed to load dashboard data</div>;
  }

  // Prepare chart data
  const bookingChartData = [
    { name: 'Confirmed', value: stats.bookings.confirmed },
    { name: 'Pending', value: stats.bookings.pending },
    { name: 'Cancelled', value: stats.bookings.cancelled },
    { name: 'Refunded', value: stats.bookings.refunded },
  ];

  const paymentChartData = [
    { name: 'Successful', value: stats.payments.successful },
    { name: 'Pending', value: stats.payments.pending },
    { name: 'Failed', value: stats.payments.failed },
  ];

  const scanChartData = [
    { name: 'Valid', value: stats.scans.valid },
    { name: 'Duplicate', value: stats.scans.duplicate },
    { name: 'Invalid', value: stats.scans.invalid },
  ];

  const userChartData = Object.entries(stats.users).map(([role, count]) => ({
    name: role.charAt(0).toUpperCase() + role.slice(1),
    value: count,
  }));

  return (
    <div className="min-h-screen bg-gray-50">
      <div className="max-w-7xl mx-auto p-6">
        {/* Header */}
        <div className="flex justify-between items-center mb-8">
          <div>
            <h1 className="text-3xl font-bold text-gray-900">Admin Dashboard</h1>
            <p className="text-gray-600 mt-2">System-wide analytics and management</p>
          </div>
          <div className="flex gap-4">
            <label className="flex items-center gap-2 cursor-pointer">
              <input
                type="checkbox"
                checked={autoRefresh}
                onChange={(e) => setAutoRefresh(e.target.checked)}
                className="w-4 h-4"
              />
              <span className="text-gray-700">Auto-refresh</span>
            </label>
            <button
              onClick={loadDashboardData}
              className="px-4 py-2 bg-blue-600 text-white rounded hover:bg-blue-700"
            >
              Refresh
            </button>
          </div>
        </div>

        {/* Tab Navigation */}
        <div className="flex gap-4 mb-6 border-b border-gray-200">
          {(['overview', 'refunds', 'audit', 'events'] as const).map(tab => (
            <button
              key={tab}
              onClick={() => setActiveTab(tab)}
              className={`pb-3 px-4 font-medium ${
                activeTab === tab
                  ? 'border-b-2 border-blue-600 text-blue-600'
                  : 'text-gray-600 hover:text-gray-900'
              }`}
            >
              {tab.charAt(0).toUpperCase() + tab.slice(1)}
            </button>
          ))}
        </div>

        {/* Overview Tab */}
        {activeTab === 'overview' && (
          <div className="space-y-6">
            {/* Key Metrics */}
            <div className="grid grid-cols-1 md:grid-cols-4 gap-4">
              <div className="bg-white p-6 rounded-lg shadow">
                <h3 className="text-gray-500 text-sm font-medium">Total Revenue</h3>
                <p className="text-3xl font-bold text-gray-900 mt-2">₹{stats.revenue.total}</p>
                <p className="text-sm text-gray-600 mt-1">Today: ₹{stats.revenue.today}</p>
              </div>
              
              <div className="bg-white p-6 rounded-lg shadow">
                <h3 className="text-gray-500 text-sm font-medium">Total Bookings</h3>
                <p className="text-3xl font-bold text-gray-900 mt-2">{stats.bookings.total}</p>
                <p className="text-sm text-green-600 mt-1">✓ {stats.bookings.confirmed} confirmed</p>
              </div>
              
              <div className="bg-white p-6 rounded-lg shadow">
                <h3 className="text-gray-500 text-sm font-medium">Total Events</h3>
                <p className="text-3xl font-bold text-gray-900 mt-2">{stats.events.total}</p>
                <p className="text-sm text-blue-600 mt-1">📅 {stats.events.upcoming} upcoming</p>
              </div>
              
              <div className="bg-white p-6 rounded-lg shadow">
                <h3 className="text-gray-500 text-sm font-medium">Valid Scans</h3>
                <p className="text-3xl font-bold text-gray-900 mt-2">{stats.scans.valid}</p>
                <p className="text-sm text-red-600 mt-1">⚠️ {stats.scans.duplicate} duplicates</p>
              </div>
            </div>

            {/* Charts */}
            <div className="grid grid-cols-1 md:grid-cols-2 gap-6">
              {/* Bookings Distribution */}
              <div className="bg-white p-6 rounded-lg shadow">
                <h3 className="text-lg font-semibold text-gray-900 mb-4">Booking Status</h3>
                <ResponsiveContainer width="100%" height={300}>
                  <PieChart>
                    <Pie
                      data={bookingChartData}
                      cx="50%"
                      cy="50%"
                      labelLine={false}
                      label={({ name, value }) => `${name}: ${value}`}
                      outerRadius={80}
                      fill="#8884d8"
                      dataKey="value"
                    >
                      {bookingChartData.map((entry, index) => (
                        <Cell key={`cell-${index}`} fill={COLORS[index % COLORS.length]} />
                      ))}
                    </Pie>
                    <Tooltip />
                  </PieChart>
                </ResponsiveContainer>
              </div>

              {/* Scan Results */}
              <div className="bg-white p-6 rounded-lg shadow">
                <h3 className="text-lg font-semibold text-gray-900 mb-4">Scan Results</h3>
                <ResponsiveContainer width="100%" height={300}>
                  <BarChart data={scanChartData}>
                    <CartesianGrid strokeDasharray="3 3" />
                    <XAxis dataKey="name" />
                    <YAxis />
                    <Tooltip />
                    <Bar dataKey="value" fill="#3b82f6" />
                  </BarChart>
                </ResponsiveContainer>
              </div>

              {/* Users by Role */}
              <div className="bg-white p-6 rounded-lg shadow">
                <h3 className="text-lg font-semibold text-gray-900 mb-4">Users by Role</h3>
                <ResponsiveContainer width="100%" height={300}>
                  <BarChart data={userChartData}>
                    <CartesianGrid strokeDasharray="3 3" />
                    <XAxis dataKey="name" />
                    <YAxis />
                    <Tooltip />
                    <Bar dataKey="value" fill="#10b981" />
                  </BarChart>
                </ResponsiveContainer>
              </div>

              {/* Payment Status */}
              <div className="bg-white p-6 rounded-lg shadow">
                <h3 className="text-lg font-semibold text-gray-900 mb-4">Payment Status</h3>
                <ResponsiveContainer width="100%" height={300}>
                  <BarChart data={paymentChartData}>
                    <CartesianGrid strokeDasharray="3 3" />
                    <XAxis dataKey="name" />
                    <YAxis />
                    <Tooltip />
                    <Bar dataKey="value" fill="#f59e0b" />
                  </BarChart>
                </ResponsiveContainer>
              </div>
            </div>
          </div>
        )}

        {/* Refunds Tab */}
        {activeTab === 'refunds' && (
          <div className="bg-white rounded-lg shadow p-6">
            <div className="flex justify-between items-center mb-6">
              <h3 className="text-lg font-semibold text-gray-900">Refund Requests</h3>
              <button
                onClick={() => exportToCSV(refunds, 'refunds.csv')}
                className="px-4 py-2 bg-green-600 text-white rounded hover:bg-green-700"
              >
                Export CSV
              </button>
            </div>

            <div className="mb-4 flex gap-2">
              {['all', 'pending', 'processed', 'failed'].map(status => (
                <button
                  key={status}
                  onClick={() => setRefundFilter(status)}
                  className={`px-4 py-2 rounded ${
                    refundFilter === status
                      ? 'bg-blue-600 text-white'
                      : 'bg-gray-100 text-gray-700 hover:bg-gray-200'
                  }`}
                >
                  {status.charAt(0).toUpperCase() + status.slice(1)}
                </button>
              ))}
            </div>

            <div className="overflow-x-auto">
              <table className="w-full text-sm">
                <thead className="bg-gray-50 border-b">
                  <tr>
                    <th className="px-4 py-3 text-left font-semibold">Booking ID</th>
                    <th className="px-4 py-3 text-left font-semibold">Customer</th>
                    <th className="px-4 py-3 text-left font-semibold">Amount</th>
                    <th className="px-4 py-3 text-left font-semibold">Status</th>
                    <th className="px-4 py-3 text-left font-semibold">Requested</th>
                    <th className="px-4 py-3 text-left font-semibold">Actions</th>
                  </tr>
                </thead>
                <tbody>
                  {refunds
                    .filter(r => refundFilter === 'all' || r.status.toLowerCase() === refundFilter)
                    .map(refund => (
                      <tr key={refund.id} className="border-b hover:bg-gray-50">
                        <td className="px-4 py-3">{refund.booking_id}</td>
                        <td className="px-4 py-3">{refund.booking_user}</td>
                        <td className="px-4 py-3">₹{refund.amount}</td>
                        <td className="px-4 py-3">
                          <span className={`px-2 py-1 rounded text-xs font-medium ${
                            refund.status.toLowerCase() === 'pending' ? 'bg-yellow-100 text-yellow-800' :
                            refund.status.toLowerCase() === 'processed' ? 'bg-green-100 text-green-800' :
                            'bg-red-100 text-red-800'
                          }`}>
                            {refund.status}
                          </span>
                        </td>
                        <td className="px-4 py-3">{new Date(refund.requested_at).toLocaleDateString()}</td>
                        <td className="px-4 py-3">
                          {refund.status.toLowerCase() === 'pending' && (
                            <button
                              onClick={() => handleRefundStatusUpdate(refund.id, 'submitted')}
                              className="text-blue-600 hover:text-blue-800 font-medium"
                            >
                              Approve
                            </button>
                          )}
                        </td>
                      </tr>
                    ))}
                </tbody>
              </table>
            </div>
          </div>
        )}

        {/* Audit Log Tab */}
        {activeTab === 'audit' && (
          <div className="bg-white rounded-lg shadow p-6">
            <h3 className="text-lg font-semibold text-gray-900 mb-6">Audit Log</h3>
            
            <div className="space-y-4">
              {auditLogs.map(log => (
                <div key={log.id} className="border-l-4 border-blue-600 pl-4 py-3">
                  <div className="flex justify-between items-start">
                    <div>
                      <p className="font-semibold text-gray-900">{log.action.replace(/_/g, ' ')}</p>
                      <p className="text-sm text-gray-600">
                        by <strong>{log.actor}</strong> on <strong>{log.target_type}</strong> #{log.target_id}
                      </p>
                    </div>
                    <p className="text-xs text-gray-500">
                      {new Date(log.timestamp).toLocaleString()}
                    </p>
                  </div>
                  {Object.keys(log.metadata).length > 0 && (
                    <details className="mt-2">
                      <summary className="text-sm text-gray-600 cursor-pointer hover:text-gray-900">
                        Metadata
                      </summary>
                      <pre className="mt-2 p-2 bg-gray-100 rounded text-xs overflow-auto max-h-32">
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
    </div>
  );
};

export default AdminDashboardEnhanced;
