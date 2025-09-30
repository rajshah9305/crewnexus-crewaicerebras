'use client';

import { AlertTriangle, RefreshCw } from 'lucide-react';
import { Button } from './Button';
import { cn } from '@/lib/utils';

interface ErrorMessageProps {
  title?: string;
  message: string;
  onRetry?: () => void;
  className?: string;
  variant?: 'default' | 'inline';
}

export function ErrorMessage({
  title = 'Something went wrong',
  message,
  onRetry,
  className,
  variant = 'default',
}: ErrorMessageProps) {
  if (variant === 'inline') {
    return (
      <div className={cn('flex items-center gap-2 text-red-600 dark:text-red-400', className)}>
        <AlertTriangle className="h-4 w-4" />
        <span className="text-sm">{message}</span>
      </div>
    );
  }

  return (
    <div className={cn(
      'flex flex-col items-center justify-center p-8 text-center',
      'bg-red-50 dark:bg-red-900/20 border border-red-200 dark:border-red-800 rounded-lg',
      className
    )}>
      <AlertTriangle className="h-12 w-12 text-red-500 dark:text-red-400 mb-4" />
      
      <h3 className="text-lg font-semibold text-red-900 dark:text-red-100 mb-2">
        {title}
      </h3>
      
      <p className="text-red-700 dark:text-red-300 mb-6 max-w-md">
        {message}
      </p>
      
      {onRetry && (
        <Button
          onClick={onRetry}
          variant="outline"
          className="border-red-300 text-red-700 hover:bg-red-50 dark:border-red-700 dark:text-red-300 dark:hover:bg-red-900/30"
        >
          <RefreshCw className="h-4 w-4 mr-2" />
          Try Again
        </Button>
      )}
    </div>
  );
}