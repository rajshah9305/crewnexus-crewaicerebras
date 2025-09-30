'use client';

import { useQuery } from '@tanstack/react-query';
import { DashboardLayout } from '@/components/layout/DashboardLayout';
import { DashboardMetrics } from '@/components/dashboard/DashboardMetrics';
import { RecentActivity } from '@/components/dashboard/RecentActivity';
import { QuickActions } from '@/components/dashboard/QuickActions';
import { SystemStatus } from '@/components/dashboard/SystemStatus';
import { LoadingSpinner } from '@/components/ui/LoadingSpinner';
import { ErrorMessage } from '@/components/ui/ErrorMessage';
import { monitoringApi } from '@/lib/api/monitoring';

export default function DashboardPage() {
  const { data: metrics, isLoading: metricsLoading, error: metricsError } = useQuery({
    queryKey: ['dashboard-metrics'],
    queryFn: monitoringApi.getDashboardMetrics,
    staleTime: 30 * 1000, // 30 seconds
  });

  const { data: systemHealth, isLoading: healthLoading, error: healthError } = useQuery({
    queryKey: ['system-health'],
    queryFn: monitoringApi.getSystemHealth,
    staleTime: 60 * 1000, // 1 minute
  });

  if (metricsLoading || healthLoading) {
    return (
      <DashboardLayout>
        <div className="flex items-center justify-center min-h-[60vh]">
          <LoadingSpinner size="large" />
        </div>
      </DashboardLayout>
    );
  }

  if (metricsError || healthError) {
    return (
      <DashboardLayout>
        <div className="container mx-auto px-4 py-8">
          <ErrorMessage 
            title="Failed to load dashboard data"
            message={metricsError?.message || healthError?.message || 'An unexpected error occurred'}
            onRetry={() => {
              if (metricsError) window.location.reload();
            }}
          />
        </div>
      </DashboardLayout>
    );
  }

  return (
    <DashboardLayout>
      <div className="container mx-auto px-4 py-8 space-y-8">
        {/* Header */}
        <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-4">
          <div>
            <h1 className="text-3xl font-bold text-gradient-primary mb-2">
              Dashboard
            </h1>
            <p className="text-gray-600 dark:text-gray-400">
              Monitor your AI agents, crews, and workflows in real-time
            </p>
          </div>
          
          <div className="flex items-center gap-4">
            <SystemStatus health={systemHealth} />
          </div>
        </div>

        {/* Metrics Grid */}
        <DashboardMetrics metrics={metrics} />

        <div className="grid grid-cols-1 lg:grid-cols-3 gap-8">
          {/* Recent Activity */}
          <div className="lg:col-span-2">
            <RecentActivity 
              recentExecutions={metrics?.recent_executions || []}
              recentErrors={metrics?.recent_errors || []}
            />
          </div>

          {/* Quick Actions */}
          <div>
            <QuickActions />
          </div>
        </div>

        {/* Performance Charts */}
        <div className="grid grid-cols-1 lg:grid-cols-2 gap-8">
          <div className="card">
            <h3 className="text-lg font-semibold mb-4">Execution Success Rate</h3>
            <div className="h-64 flex items-center justify-center text-gray-500">
              <p>Success rate charts coming soon</p>
            </div>
          </div>

          <div className="card">
            <h3 className="text-lg font-semibold mb-4">Performance Metrics</h3>
            <div className="h-64 flex items-center justify-center text-gray-500">
              <p>Performance charts coming soon</p>
            </div>
          </div>
        </div>
      </div>
    </DashboardLayout>
  );
}