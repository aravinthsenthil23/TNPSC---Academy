export interface NotificationItem {
  id: string;
  notification_type: string;
  title: string;
  message: string;
  title_en: string | null;
  title_ta: string | null;
  body_en: string | null;
  body_ta: string | null;
  is_read: boolean;
  created_at: string;
  read_at: string | null;
}

export interface NotificationListResponse {
  items: NotificationItem[];
  total: number;
  unread_count: number;
}
