export type Json =
  | string
  | number
  | boolean
  | null
  | { [key: string]: Json | undefined }
  | Json[]

export type Database = {
  // Allows to automatically instantiate createClient with right options
  // instead of createClient<Database, { PostgrestVersion: 'XX' }>(URL, KEY)
  __InternalSupabase: {
    PostgrestVersion: "14.4"
  }
  public: {
    Tables: {
      circulaciones: {
        Row: {
          ausente_desde: string | null
          cancelado: boolean
          codigo_tren: string
          con_datos: boolean
          delay_segundos: number
          fecha: string
          hora_llegada: string
          hora_salida: string
          proxima_parada: string | null
          route_id: string | null
          trip_id: string
          updated_at: string
        }
        Insert: {
          ausente_desde?: string | null
          cancelado?: boolean
          codigo_tren: string
          con_datos?: boolean
          delay_segundos?: number
          fecha: string
          hora_llegada: string
          hora_salida: string
          proxima_parada?: string | null
          route_id?: string | null
          trip_id: string
          updated_at?: string
        }
        Update: {
          ausente_desde?: string | null
          cancelado?: boolean
          codigo_tren?: string
          con_datos?: boolean
          delay_segundos?: number
          fecha?: string
          hora_llegada?: string
          hora_salida?: string
          proxima_parada?: string | null
          route_id?: string | null
          trip_id?: string
          updated_at?: string
        }
        Relationships: [
          {
            foreignKeyName: "circulaciones_route_id_fkey"
            columns: ["route_id"]
            isOneToOne: false
            referencedRelation: "rutas"
            referencedColumns: ["route_id"]
          },
        ]
      }
      horarios: {
        Row: {
          codigo_tren: string
          fecha: string
          llegada: string
          orden: number
          parada_id: string
          salida: string
        }
        Insert: {
          codigo_tren: string
          fecha: string
          llegada: string
          orden: number
          parada_id: string
          salida: string
        }
        Update: {
          codigo_tren?: string
          fecha?: string
          llegada?: string
          orden?: number
          parada_id?: string
          salida?: string
        }
        Relationships: [
          {
            foreignKeyName: "horarios_codigo_tren_fecha_fkey"
            columns: ["codigo_tren", "fecha"]
            isOneToOne: false
            referencedRelation: "circulaciones"
            referencedColumns: ["codigo_tren", "fecha"]
          },
          {
            foreignKeyName: "horarios_parada_id_fkey"
            columns: ["parada_id"]
            isOneToOne: false
            referencedRelation: "paradas"
            referencedColumns: ["parada_id"]
          },
        ]
      }
      observaciones: {
        Row: {
          capturado_en: string
          codigo_tren: string
          delay_segundos: number
          fecha: string
          parada_id: string | null
        }
        Insert: {
          capturado_en: string
          codigo_tren: string
          delay_segundos: number
          fecha: string
          parada_id?: string | null
        }
        Update: {
          capturado_en?: string
          codigo_tren?: string
          delay_segundos?: number
          fecha?: string
          parada_id?: string | null
        }
        Relationships: [
          {
            foreignKeyName: "observaciones_codigo_tren_fecha_fkey"
            columns: ["codigo_tren", "fecha"]
            isOneToOne: false
            referencedRelation: "circulaciones"
            referencedColumns: ["codigo_tren", "fecha"]
          },
        ]
      }
      paradas: {
        Row: {
          latitud: number
          longitud: number
          nombre: string
          parada_id: string
        }
        Insert: {
          latitud: number
          longitud: number
          nombre: string
          parada_id: string
        }
        Update: {
          latitud?: number
          longitud?: number
          nombre?: string
          parada_id?: string
        }
        Relationships: []
      }
      posiciones: {
        Row: {
          capturado_en: string
          codigo_tren: string
          estado: string | null
          fecha: string | null
          latitud: number
          longitud: number
          parada_id: string | null
          vehiculo_id: string
        }
        Insert: {
          capturado_en: string
          codigo_tren: string
          estado?: string | null
          fecha?: string | null
          latitud: number
          longitud: number
          parada_id?: string | null
          vehiculo_id: string
        }
        Update: {
          capturado_en?: string
          codigo_tren?: string
          estado?: string | null
          fecha?: string | null
          latitud?: number
          longitud?: number
          parada_id?: string | null
          vehiculo_id?: string
        }
        Relationships: [
          {
            foreignKeyName: "posiciones_codigo_tren_fecha_fkey"
            columns: ["codigo_tren", "fecha"]
            isOneToOne: false
            referencedRelation: "circulaciones"
            referencedColumns: ["codigo_tren", "fecha"]
          },
        ]
      }
      retrasos_tramo: {
        Row: {
          delay_segundos: number
          desde: string
          fecha: string
          hasta: string
          route_id: string
          trenes: number
        }
        Insert: {
          delay_segundos: number
          desde: string
          fecha: string
          hasta: string
          route_id: string
          trenes: number
        }
        Update: {
          delay_segundos?: number
          desde?: string
          fecha?: string
          hasta?: string
          route_id?: string
          trenes?: number
        }
        Relationships: [
          {
            foreignKeyName: "retrasos_tramo_desde_fkey"
            columns: ["desde"]
            isOneToOne: false
            referencedRelation: "paradas"
            referencedColumns: ["parada_id"]
          },
          {
            foreignKeyName: "retrasos_tramo_hasta_fkey"
            columns: ["hasta"]
            isOneToOne: false
            referencedRelation: "paradas"
            referencedColumns: ["parada_id"]
          },
          {
            foreignKeyName: "retrasos_tramo_route_id_fkey"
            columns: ["route_id"]
            isOneToOne: false
            referencedRelation: "rutas"
            referencedColumns: ["route_id"]
          },
        ]
      }
      rutas: {
        Row: {
          destino_nombre: string
          origen_nombre: string
          route_id: string
          tipo_servicio: string
          updated_at: string
        }
        Insert: {
          destino_nombre?: string
          origen_nombre?: string
          route_id: string
          tipo_servicio?: string
          updated_at?: string
        }
        Update: {
          destino_nombre?: string
          origen_nombre?: string
          route_id?: string
          tipo_servicio?: string
          updated_at?: string
        }
        Relationships: []
      }
    }
    Views: {
      [_ in never]: never
    }
    Functions: {
      actualizar_delays: {
        Args: { p_actualizaciones: Json; p_ahora: string }
        Returns: number
      }
      actualizar_posiciones: {
        Args: { p_ahora: string; p_posiciones: Json }
        Returns: number
      }
      cargar_dia: {
        Args: { p_circulaciones: Json; p_fecha: string; p_horarios: Json }
        Returns: number
      }
      reiniciar_delays_ausentes: {
        Args: { p_ahora: string; p_presentes: string[] }
        Returns: number
      }
      resumir_tramos: { Args: { p_fecha: string }; Returns: number }
      retraso_por_tramo: {
        Args: {
          p_desde: string
          p_destino?: string
          p_hasta: string
          p_origen?: string
          p_tipo?: string
        }
        Returns: {
          delay_segundos: number
          parada_a: string
          parada_b: string
          trenes: number
        }[]
      }
    }
    Enums: {
      [_ in never]: never
    }
    CompositeTypes: {
      [_ in never]: never
    }
  }
}

type DatabaseWithoutInternals = Omit<Database, "__InternalSupabase">

type DefaultSchema = DatabaseWithoutInternals[Extract<keyof Database, "public">]

export type Tables<
  DefaultSchemaTableNameOrOptions extends
    | keyof (DefaultSchema["Tables"] & DefaultSchema["Views"])
    | { schema: keyof DatabaseWithoutInternals },
  TableName extends DefaultSchemaTableNameOrOptions extends {
    schema: keyof DatabaseWithoutInternals
  }
    ? keyof (DatabaseWithoutInternals[DefaultSchemaTableNameOrOptions["schema"]]["Tables"] &
        DatabaseWithoutInternals[DefaultSchemaTableNameOrOptions["schema"]]["Views"])
    : never = never,
> = DefaultSchemaTableNameOrOptions extends {
  schema: keyof DatabaseWithoutInternals
}
  ? (DatabaseWithoutInternals[DefaultSchemaTableNameOrOptions["schema"]]["Tables"] &
      DatabaseWithoutInternals[DefaultSchemaTableNameOrOptions["schema"]]["Views"])[TableName] extends {
      Row: infer R
    }
    ? R
    : never
  : DefaultSchemaTableNameOrOptions extends keyof (DefaultSchema["Tables"] &
        DefaultSchema["Views"])
    ? (DefaultSchema["Tables"] &
        DefaultSchema["Views"])[DefaultSchemaTableNameOrOptions] extends {
        Row: infer R
      }
      ? R
      : never
    : never

export type TablesInsert<
  DefaultSchemaTableNameOrOptions extends
    | keyof DefaultSchema["Tables"]
    | { schema: keyof DatabaseWithoutInternals },
  TableName extends DefaultSchemaTableNameOrOptions extends {
    schema: keyof DatabaseWithoutInternals
  }
    ? keyof DatabaseWithoutInternals[DefaultSchemaTableNameOrOptions["schema"]]["Tables"]
    : never = never,
> = DefaultSchemaTableNameOrOptions extends {
  schema: keyof DatabaseWithoutInternals
}
  ? DatabaseWithoutInternals[DefaultSchemaTableNameOrOptions["schema"]]["Tables"][TableName] extends {
      Insert: infer I
    }
    ? I
    : never
  : DefaultSchemaTableNameOrOptions extends keyof DefaultSchema["Tables"]
    ? DefaultSchema["Tables"][DefaultSchemaTableNameOrOptions] extends {
        Insert: infer I
      }
      ? I
      : never
    : never

export type TablesUpdate<
  DefaultSchemaTableNameOrOptions extends
    | keyof DefaultSchema["Tables"]
    | { schema: keyof DatabaseWithoutInternals },
  TableName extends DefaultSchemaTableNameOrOptions extends {
    schema: keyof DatabaseWithoutInternals
  }
    ? keyof DatabaseWithoutInternals[DefaultSchemaTableNameOrOptions["schema"]]["Tables"]
    : never = never,
> = DefaultSchemaTableNameOrOptions extends {
  schema: keyof DatabaseWithoutInternals
}
  ? DatabaseWithoutInternals[DefaultSchemaTableNameOrOptions["schema"]]["Tables"][TableName] extends {
      Update: infer U
    }
    ? U
    : never
  : DefaultSchemaTableNameOrOptions extends keyof DefaultSchema["Tables"]
    ? DefaultSchema["Tables"][DefaultSchemaTableNameOrOptions] extends {
        Update: infer U
      }
      ? U
      : never
    : never

export type Enums<
  DefaultSchemaEnumNameOrOptions extends
    | keyof DefaultSchema["Enums"]
    | { schema: keyof DatabaseWithoutInternals },
  EnumName extends DefaultSchemaEnumNameOrOptions extends {
    schema: keyof DatabaseWithoutInternals
  }
    ? keyof DatabaseWithoutInternals[DefaultSchemaEnumNameOrOptions["schema"]]["Enums"]
    : never = never,
> = DefaultSchemaEnumNameOrOptions extends {
  schema: keyof DatabaseWithoutInternals
}
  ? DatabaseWithoutInternals[DefaultSchemaEnumNameOrOptions["schema"]]["Enums"][EnumName]
  : DefaultSchemaEnumNameOrOptions extends keyof DefaultSchema["Enums"]
    ? DefaultSchema["Enums"][DefaultSchemaEnumNameOrOptions]
    : never

export type CompositeTypes<
  PublicCompositeTypeNameOrOptions extends
    | keyof DefaultSchema["CompositeTypes"]
    | { schema: keyof DatabaseWithoutInternals },
  CompositeTypeName extends PublicCompositeTypeNameOrOptions extends {
    schema: keyof DatabaseWithoutInternals
  }
    ? keyof DatabaseWithoutInternals[PublicCompositeTypeNameOrOptions["schema"]]["CompositeTypes"]
    : never = never,
> = PublicCompositeTypeNameOrOptions extends {
  schema: keyof DatabaseWithoutInternals
}
  ? DatabaseWithoutInternals[PublicCompositeTypeNameOrOptions["schema"]]["CompositeTypes"][CompositeTypeName]
  : PublicCompositeTypeNameOrOptions extends keyof DefaultSchema["CompositeTypes"]
    ? DefaultSchema["CompositeTypes"][PublicCompositeTypeNameOrOptions]
    : never

export const Constants = {
  public: {
    Enums: {},
  },
} as const
