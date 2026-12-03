/**
 * Phase 5: Enhanced Organizer Dashboard
 * 
 * Features:
 * - Event list with real-time metrics
 * - Sales analytics by ticket tier
 * - Attendee management
 * - Staff performance tracking
 * - Duplicate scan detection
 * - Export functionality (CSV)
 * - Real-time refresh
 */

import React, { useState, useEffect } from 'react';
import { BarChart, Bar, PieChart, Pie, LineChart, Line, XAxis, YAxis, CartesianGrid, Tooltip, Legend, ResponsiveContainer, Cell } from 'recharts';
import { api } from '../../api';

interface Event {
  event_id: number;
  event_name: string;
  venue: string;
  status: string;
  starts_at: string;
  ends_at: string;
  bookings: { total: number; confirmed: number; cancelled: number };
  revenue: string;
  tickets: { issued: number; used: number; cancelled: number };
  staff: number;
  scans: { total: number; valid: number; duplicate: number };
}

interface Attendee {
  booking_id: number;
  customer_name: string;
  email: string;
  tickets: number;
  total_amount: string;
  payment_date: string | null;
  created_at: string;
}

interface SalesTier {
  tier_name: string;
  tier_id: number;
  tickets_sold: number;
  revenue: string;
  average_price: string;
}

interface StaffPerformance {
  staff_id: number;
  staff_name: string;
  total_scans: number;
  valid_scans: number;
  duplicate_attempts: number;
  invalid_tokens: number;
  accuracy_rate: string;
}

interface DuplicateScan {
  ticket_id: number | null;
  ticket_number: string | null;
  first_scan_time: string | null;
  first_scan_staff: string | null;
  duplicate_scan_time: string;
  duplicate_staff: string | null;
  time_difference_seconds: number | null;
}

const COLORS = ['#3b82f6', '#10b981', '#f59e0b', '#ef4444', '#8b5cf6'];

export const OrganizerDashboardEnhanced: React.FC = () => {
  const [events, setEvents] = useState<Event[]>([]);
  const [selectedEvent, setSelectedEvent] = useState<Event | null>(null);
  const [attendees, setAttendees] = useState<Attendee[]>([]);
  const [salesData, setSalesData] = useState<any>(null);
  const [staffPerformance, setStaffPerformance] = useState<StaffPerformance[]>([]);
  const [duplicateScans, setDuplicateScans] = useState<DuplicateScan[]>([]);
  const [loading, setLoading] = useState(true);
  const [activeTab, setActiveTab] = useState<'events' | 'attendees' | 'sales' | 'staff' | 'duplicates'>('events');
  const [autoRefresh, setAutoRefresh] = useState(true);

  useEffect(() => {
    loadOrganizerData();
    
    if (autoRefresh) {
      const interval = setInterval(loadOrganizerData, 30000);
      return () => clearInterval(interval);
    }
  }, [autoRefresh]);

  const loadOrganizerData = async () => {
    try {
      setLoading(true);
      
      // Load events
      const eventsResponse = await api.get('/organizer/dashboard/events/');
      setEvents(eventsResponse.data.results);
      
      if (eventsResponse.data.results.length > 0 && !selectedEvent) {
        setSelectedEvent(eventsResponse.data.results[0]);
      }
    } catch (error) {
      console.error('Failed to load organizer data:', error);
    } finally {
      setLoading(false);
    }
  };

  const loadEventDetails = async (eventId: number) => {
    try {
      setLoading(true);
      
      // Load attendees
      const attendeesResponse = await api.get(`/organizer/events/${eventId}/attendees/`);
      setAttendees(attendeesResponse.data.results);
      
      // Load sales analytics
      const salesResponse = await api.get(`/organizer/events/${eventId}/sales-analytics/`);
      setSalesData(salesResponse.data);
      
      // Load staff performance
      const staffResponse = await api.get(`/organizer/events/${eventId}/staff-performance/`);
      setStaffPerformance(staffResponse.data.results);
      
      // Load duplicate scans
      const duplicatesResponse = await api.get(`/organizer/events/${eventId}/duplicates/`);
      setDuplicateScans(duplicatesResponse.data.results);
    } catch (error) {
      console.error('Failed to load event details:', error);
    } finally {
      setLoading(false);
    }
  };

  const handleEventSelect = (event: Event) => {
    setSelectedEvent(event);
    loadEventDetails(event.event_id);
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

  if (loading && events.length === 0) {
    return (
      <div className="flex items-center justify-center h-screen">
        <div className="text-xl text-gray-600">Loading dashboard...</div>
      </div>
    );
  }

  if (events.length === 0) {
    return (
      <div className="min-h-screen bg-gray-50 p-6">
        <div className="text-center py-12">
          <h2 className="text-2xl font-semibold text-gray-900">No Events Yet</h2>
          <p className="text-gray-600 mt-2">Create your first event to get started</p>
        </div>
      </div>
    );
  }

  // Prepare chart data for sales
  const tierChartData = salesData?.by_tier || [];
  const statusChartData = salesData?.by_status || [];

  return (
    <div className="min-h-screen bg-gray-50">
      <div className="max-w-7xl mx-auto p-6">
        {/* Header */}
        <div className="flex justify-between items-center mb-8">
          <div>
            <h1 className="text-3xl font-bold text-gray-900">Organizer Dashboard</h1>
            <p className="text-gray-600 mt-2">Manage and analyze your events</p>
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
              onClick={loadOrganizerData}
              className="px-4 py-2 bg-blue-600 text-white rounded hover:bg-blue-700"
            >
              Refresh
            </button>
          </div>
        </div>

        {/* Event Selection */}
        <div className="bg-white rounded-lg shadow p-4 mb-6">
          <h3 className="text-sm font-medium text-gray-700 mb-3">Select Event</h3>
          <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-3">
            {events.map(event => (
              <button
                key={event.event_id}
                onClick={() => handleEventSelect(event)}
                className={`p-3 rounded-lg border-2 text-left transition-all ${
                  selectedEvent?.event_id === event.event_id
                    ? 'border-blue-600 bg-blue-50'
                    : 'border-gray-200 hover:border-gray-300'
                }`}
              >
                <p className="font-semibold text-gray-900">{event.event_name}</p>
                <p className="text-sm text-gray-600">{event.venue}</p>
                <p className="text-xs text-gray-500 mt-1">
                  {event.bookings.confirmed} bookings • ₹{event.revenue}
                </p>
              </button>
            ))}
          </div>
        </div>

        {selectedEvent && (
          <>
            {/* Quick Stats */}
            <div className="grid grid-cols-1 md:grid-cols-4 gap-4 mb-6">
              <div className="bg-white p-4 rounded-lg shadow">
                <h4 className="text-gray-500 text-sm font-medium">Total Revenue</h4>
                <p className="text-2xl font-bold text-gray-900 mt-2">₹{selectedEvent.revenue}</p>
              </div>
              
              <div className="bg-white p-4 rounded-lg shadow">
                <h4 className="text-gray-500 text-sm font-medium">Confirmed Bookings</h4>
                <p className="text-2xl font-bold text-gray-900 mt-2">{selectedEvent.bookings.confirmed}</p>
              </div>
              
              <div className="bg-white p-4 rounded-lg shadow">
                <h4 className="text-gray-500 text-sm font-medium">Valid Scans</h4>
                <p className="text-2xl font-bold text-gray-900 mt-2">{selectedEvent.scans.valid}</p>
              </div>
              
              <div className="bg-white p-4 rounded-lg shadow">
                <h4 className="text-gray-500 text-sm font-medium">Active Staff</h4>
                <p className="text-2xl font-bold text-gray-900 mt-2">{selectedEvent.staff}</p>
              </div>
            </div>

            {/* Tab Navigation */}
            <div className="flex gap-4 mb-6 border-b border-gray-200">
              {(['events', 'attendees', 'sales', 'staff', 'duplicates'] as const).map(tab => (
                <button
                  key={tab}
                  onClick={() => setActiveTab(tab)}
                  className={`pb-3 px-4 font-medium ${
                    activeTab === tab
                      ? 'border-b-2 border-blue-600 text-blue-600'
                      : 'text-gray-600 hover:text-gray-900'
                  }`}
                >
                  {tab.charAt(0).toUpperCase() + tab.slice(1).replace(/s$/, '')}
                </button>
              ))}
            </div>

            {/* Attendees Tab */}
            {activeTab === 'attendees' && (
              <div className="bg-white rounded-lg shadow p-6">
                <div className="flex justify-between items-center mb-6">
                  <h3 className="text-lg font-semibold text-gray-900">Attendees</h3>
                  <button
                    onClick={() => exportToCSV(attendees, `attendees-${selectedEvent.event_id}.csv`)}
                    className="px-4 py-2 bg-green-600 text-white rounded hover:bg-green-700"
                  >
                    Export CSV
                  </button>
                </div>

                <div className="overflow-x-auto">
                  <table className="w-full text-sm">
                    <thead className="bg-gray-50 border-b">
                      <tr>
                        <th className="px-4 py-3 text-left font-semibold">Name</th>
                        <th className="px-4 py-3 text-left font-semibold">Email</th>
                        <th className="px-4 py-3 text-left font-semibold">Tickets</th>
                        <th className="px-4 py-3 text-left font-semibold">Amount</th>
                        <th className="px-4 py-3 text-left font-semibold">Payment Date</th>
                      </tr>
                    </thead>
                    <tbody>
                      {attendees.map(attendee => (
                        <tr key={attendee.booking_id} className="border-b hover:bg-gray-50">
                          <td className="px-4 py-3 font-medium">{attendee.customer_name}</td>
                          <td className="px-4 py-3">{attendee.email}</td>
                          <td className="px-4 py-3">{attendee.tickets}</td>
                          <td className="px-4 py-3">₹{attendee.total_amount}</td>
                          <td className="px-4 py-3">
                            {attendee.payment_date 
                              ? new Date(attendee.payment_date).toLocaleDateString()
                              : '-'
                            }
                          </td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              </div>
            )}

            {/* Sales Tab */}
            {activeTab === 'sales' && salesData && (
              <div className="space-y-6">
                {/* Summary Stats */}
                <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
                  <div className="bg-white p-4 rounded-lg shadow">
                    <h4 className="text-gray-500 text-sm font-medium">Total Tickets</h4>
                    <p className="text-2xl font-bold text-gray-900 mt-2">
                      {salesData.summary.total_tickets}
                    </p>
                  </div>
                  
                  <div className="bg-white p-4 rounded-lg shadow">
                    <h4 className="text-gray-500 text-sm font-medium">Total Revenue</h4>
                    <p className="text-2xl font-bold text-gray-900 mt-2">
                      ₹{salesData.summary.total_revenue}
                    </p>
                  </div>
                  
                  <div className="bg-white p-4 rounded-lg shadow">
                    <h4 className="text-gray-500 text-sm font-medium">Avg Ticket Price</h4>
                    <p className="text-2xl font-bold text-gray-900 mt-2">
                      ₹{salesData.summary.average_ticket_price}
                    </p>
                  </div>
                </div>

                {/* Charts */}
                <div className="grid grid-cols-1 md:grid-cols-2 gap-6">
                  <div className="bg-white p-6 rounded-lg shadow">
                    <h3 className="text-lg font-semibold text-gray-900 mb-4">Sales by Tier</h3>
                    <ResponsiveContainer width="100%" height={300}>
                      <BarChart data={tierChartData}>
                        <CartesianGrid strokeDasharray="3 3" />
                        <XAxis dataKey="tier_name" />
                        <YAxis yAxisId="left" />
                        <YAxis yAxisId="right" orientation="right" />
                        <Tooltip />
                        <Legend />
                        <Bar yAxisId="left" dataKey="tickets_sold" fill="#3b82f6" name="Tickets" />
                        <Bar yAxisId="right" dataKey="revenue" fill="#10b981" name="Revenue" />
                      </BarChart>
                    </ResponsiveContainer>
                  </div>

                  <div className="bg-white p-6 rounded-lg shadow">
                    <h3 className="text-lg font-semibold text-gray-900 mb-4">Booking Status</h3>
                    <ResponsiveContainer width="100%" height={300}>
                      <PieChart>
                        <Pie
                          data={statusChartData}
                          cx="50%"
                          cy="50%"
                          labelLine={false}
                          label={(props: any) => `${props.status || props.name}: ${props.count || props.value}`}
                          outerRadius={80}
                          fill="#8884d8"
                          dataKey="count"
                        >
                          {statusChartData.map((entry: any, index: number) => (
                            <Cell key={`cell-${index}`} fill={COLORS[index % COLORS.length]} />
                          ))}
                        </Pie>
                        <Tooltip />
                      </PieChart>
                    </ResponsiveContainer>
                  </div>
                </div>

                {/* Tier Details Table */}
                <div className="bg-white rounded-lg shadow p-6">
                  <h3 className="text-lg font-semibold text-gray-900 mb-4">Tier Details</h3>
                  <div className="overflow-x-auto">
                    <table className="w-full text-sm">
                      <thead className="bg-gray-50 border-b">
                        <tr>
                          <th className="px-4 py-3 text-left font-semibold">Tier</th>
                          <th className="px-4 py-3 text-left font-semibold">Tickets Sold</th>
                          <th className="px-4 py-3 text-left font-semibold">Revenue</th>
                          <th className="px-4 py-3 text-left font-semibold">Avg Price</th>
                        </tr>
                      </thead>
                      <tbody>
                        {tierChartData.map((tier: SalesTier) => (
                          <tr key={tier.tier_id} className="border-b hover:bg-gray-50">
                            <td className="px-4 py-3 font-medium">{tier.tier_name}</td>
                            <td className="px-4 py-3">{tier.tickets_sold}</td>
                            <td className="px-4 py-3">₹{tier.revenue}</td>
                            <td className="px-4 py-3">₹{tier.average_price}</td>
                          </tr>
                        ))}
                      </tbody>
                    </table>
                  </div>
                </div>
              </div>
            )}

            {/* Staff Performance Tab */}
            {activeTab === 'staff' && (
              <div className="bg-white rounded-lg shadow p-6">
                <h3 className="text-lg font-semibold text-gray-900 mb-6">Staff Performance</h3>
                
                <div className="overflow-x-auto">
                  <table className="w-full text-sm">
                    <thead className="bg-gray-50 border-b">
                      <tr>
                        <th className="px-4 py-3 text-left font-semibold">Staff Member</th>
                        <th className="px-4 py-3 text-left font-semibold">Total Scans</th>
                        <th className="px-4 py-3 text-left font-semibold">Valid</th>
                        <th className="px-4 py-3 text-left font-semibold">Duplicates</th>
                        <th className="px-4 py-3 text-left font-semibold">Invalid</th>
                        <th className="px-4 py-3 text-left font-semibold">Accuracy</th>
                      </tr>
                    </thead>
                    <tbody>
                      {staffPerformance.map(staff => (
                        <tr key={staff.staff_id} className="border-b hover:bg-gray-50">
                          <td className="px-4 py-3 font-medium">{staff.staff_name}</td>
                          <td className="px-4 py-3">{staff.total_scans}</td>
                          <td className="px-4 py-3 text-green-600 font-medium">{staff.valid_scans}</td>
                          <td className="px-4 py-3 text-orange-600 font-medium">{staff.duplicate_attempts}</td>
                          <td className="px-4 py-3 text-red-600 font-medium">{staff.invalid_tokens}</td>
                          <td className="px-4 py-3">
                            <div className="flex items-center gap-2">
                              <div className="w-24 bg-gray-200 rounded-full h-2">
                                <div
                                  className="bg-green-600 h-2 rounded-full"
                                  style={{ width: staff.accuracy_rate }}
                                />
                              </div>
                              <span className="text-sm font-medium">{staff.accuracy_rate}</span>
                            </div>
                          </td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              </div>
            )}

            {/* Duplicates Tab */}
            {activeTab === 'duplicates' && (
              <div className="bg-white rounded-lg shadow p-6">
                <h3 className="text-lg font-semibold text-gray-900 mb-6">
                  Duplicate Scans ({duplicateScans.length})
                </h3>
                
                {duplicateScans.length === 0 ? (
                  <p className="text-gray-600 text-center py-8">No duplicate scans detected</p>
                ) : (
                  <div className="space-y-4">
                    {duplicateScans.map((dup, idx) => (
                      <div key={idx} className="border-l-4 border-orange-500 pl-4 py-3">
                        <div className="flex justify-between items-start">
                          <div>
                            <p className="font-semibold text-gray-900">
                              Ticket {dup.ticket_number}
                            </p>
                            <p className="text-sm text-gray-600 mt-1">
                              First scan by <strong>{dup.first_scan_staff}</strong> at{' '}
                              <strong>{new Date(dup.first_scan_time!).toLocaleString()}</strong>
                            </p>
                            <p className="text-sm text-orange-600 mt-1">
                              Duplicate by <strong>{dup.duplicate_staff}</strong> at{' '}
                              <strong>{new Date(dup.duplicate_scan_time).toLocaleString()}</strong>
                            </p>
                          </div>
                          <div className="text-right">
                            <p className="font-semibold text-gray-900">
                              {dup.time_difference_seconds} sec apart
                            </p>
                          </div>
                        </div>
                      </div>
                    ))}
                  </div>
                )}
              </div>
            )}
          </>
        )}
      </div>
    </div>
  );
};

export default OrganizerDashboardEnhanced;
