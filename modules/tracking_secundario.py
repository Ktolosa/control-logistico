import time
import pandas as pd
import streamlit as st
from utils import (
    buscar_trackings_masivo_2,
    eliminar_base_invoice_2,
    guardar_base_tracking_2,
    init_tracking_db_2,
    obtener_resumen_bases_2,
    to_excel_bytes,
)


def _normalizar_columnas(df):
  """Alinea nombres de columnas comunes hacia la estructura estándar:

    Máster, Package Number, Tracking Number, Valor impuestos
    """
  mapa = {}
  for col in df.columns:
    c_clean = str(col).strip().lower()
    if c_clean in ["máster", "master", "master honduras", "máster honduras"]:
      mapa[col] = "Máster"
    elif c_clean in [
        "package number",
        "package",
        "package_number",
        "numero de paquete",
        "no. paquete",
    ]:
      mapa[col] = "Package Number"
    elif c_clean in [
        "tracking number",
        "tracking",
        "tracking_number",
        "guia",
        "guía",
        "no. tracking",
    ]:
      mapa[col] = "Tracking Number"
    elif c_clean in [
        "valor impuestos",
        "impuestos",
        "impuestos l",
        "valor impuesto",
        "impuesto",
    ]:
      mapa[col] = "Valor impuestos"
  return df.rename(columns=mapa)


def show(user_info):
  init_tracking_db_2()

  st.title("🔎 Tracking Secundario (Honduras)")
  st.markdown(
      "Gestión masiva de bases (**Máster, Package Number, Tracking Number,"
      " Valor impuestos**) y comparación simultánea."
  )

  t1, t2, t3 = st.tabs(
      ["📊 Comparar Guías", "➕ Cargar Base Master", "⚙️ Gestionar Bases"]
  )

  # --- PESTAÑA 1: COMPARAR ---
  with t1:
    st.subheader("Búsqueda Masiva (Package Number y Tracking Number)")
    st.caption(
        "El sistema buscará automáticamente tus guías en ambas columnas de la"
        " base de datos (`Package Number` y `Tracking Number`)."
    )

    metodo_comparar = st.radio(
        "Método de entrada:",
        ["📝 Pegar Texto Manualmente", "📁 Cargar Archivo (Excel/CSV)"],
        horizontal=True,
        key="metodo_comp_2",
    )

    lista_buscar = []

    if metodo_comparar == "📁 Cargar Archivo (Excel/CSV)":
      uploaded_file_comp = st.file_uploader(
          "Sube tu archivo Excel o CSV con todos los paquetes a consultar",
          type=["xlsx", "xls", "csv"],
          key="uploader_comp_2",
      )
      if uploaded_file_comp is not None:
        try:
          if uploaded_file_comp.name.lower().endswith(".csv"):
            df_input = pd.read_csv(uploaded_file_comp)
          else:
            df_input = pd.read_excel(uploaded_file_comp)

          cols_seleccionadas = st.multiselect(
              "Selecciona la(s) columna(s) que contienen los Tracking / Package"
              " Numbers:",
              options=df_input.columns.tolist(),
              default=df_input.columns.tolist()[:1],
              key="cols_select_comp_2",
          )

          valores = []
          for col in cols_seleccionadas:
            valores.extend(
                df_input[col].dropna().astype(str).str.strip().tolist()
            )

          lista_buscar = list(
              set([x for x in valores if x and x.lower() != "nan"])
          )
          st.info(
              f"📋 Se detectaron **{len(lista_buscar)}** números únicos para"
              " buscar en `Package Number` y `Tracking Number`."
          )
        except Exception as e:
          st.error(f"Error al leer el archivo de búsqueda: {e}")
    else:
      txt_input = st.text_area(
          "Pegar trackings o package numbers (uno por línea)",
          height=200,
          key="compare_input_2",
          help="Pega aquí Tracking Numbers o Package Numbers.",
      )
      if txt_input.strip():
        lista_raw = [x.strip() for x in txt_input.split("\n") if x.strip()]
        lista_buscar = list(set(lista_raw))

    if st.button("🔍 Comparar contra Base", type="primary", key="btn_compare_2"):
      if not lista_buscar:
        st.warning("No hay números para consultar. Ingrese texto o suba un archivo.")
      else:
        with st.spinner(
            f"Buscando {len(lista_buscar)} números en Package Number y Tracking"
            " Number..."
        ):
          df_found = buscar_trackings_masivo_2(lista_buscar)

        encontrados_set = set()
        if not df_found.empty:
          df_found["Tracking Number"] = (
              df_found["Tracking Number"].astype(str).str.strip()
          )
          df_found["Package Number"] = (
              df_found["Package Number"].astype(str).str.strip()
          )
          encontrados_set = set(df_found["Tracking Number"]).union(
              set(df_found["Package Number"])
          )

        encontrados_lista = [t for t in lista_buscar if t in encontrados_set]
        no_encontrados = [t for t in lista_buscar if t not in encontrados_set]

        total = len(lista_buscar)
        enc = len(encontrados_lista)
        falt = len(no_encontrados)

        m1, m2, m3 = st.columns(3)
        m1.metric("Total Consultados", total)
        m2.metric("Encontrados (OK)", enc, delta_color="normal")
        m3.metric("NO Encontrados (Faltantes)", falt, delta_color="inverse")

        if falt > 0:
          st.warning(
              f"⚠️ Hay {falt} paquetes que NO se encontraron en la base de datos."
          )
          df_faltantes = pd.DataFrame(
              no_encontrados, columns=["Guías NO encontradas (Faltantes)"]
          )
          st.dataframe(df_faltantes, use_container_width=True, height=250)

          excel_faltantes = to_excel_bytes(df_faltantes, "xlsx")
          st.download_button(
              "📥 Descargar Archivo (Solo NO Encontrados)",
              excel_faltantes,
              "guias_no_encontradas.xlsx",
              "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
              type="primary",
              key="btn_down_faltantes",
          )
        else:
          st.success(
              "✅ ¡Todos los números consultados fueron encontrados en la base de"
              " datos!"
          )

        if not df_found.empty:
          with st.expander(
              f"Ver detalle de los {len(df_found)} registros ENCONTRADOS"
          ):
            df_show = df_found.drop(columns=["id"], errors="ignore")
            st.dataframe(df_show, use_container_width=True)
            excel_encontrados = to_excel_bytes(df_show, "xlsx")
            st.download_button(
                "📥 Descargar Resultados Encontrados",
                excel_encontrados,
                "guias_encontradas.xlsx",
                "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                key="btn_down_encontrados",
            )

  # --- PESTAÑA 2: CARGAR BASE DE DATOS MASTER (MÚLTIPLES ARCHIVOS) ---
  with t2:
    st.subheader("Cargar Bases de Datos (Múltiples archivos a la vez)")
    st.caption(
        "Puedes seleccionar 1, 12 o más archivos al mismo tiempo. Estructura"
        " esperada: **Máster**, **Package Number**, **Tracking Number**, **Valor"
        " impuestos**."
    )

    uploaded_masters = st.file_uploader(
        "Sube uno o varios archivos Excel / CSV",
        type=["xlsx", "xls", "csv"],
        accept_multiple_files=True,
        key="uploader_master_multi",
    )

    if uploaded_masters:
      st.info(f"📂 **{len(uploaded_masters)} archivo(s)** seleccionado(s).")
      lista_dfs = []
      errores_archivos = []
      columnas_req = [
          "Máster",
          "Package Number",
          "Tracking Number",
          "Valor impuestos",
      ]

      for archivo in uploaded_masters:
        try:
          if archivo.name.lower().endswith(".csv"):
            df_temp = pd.read_csv(archivo)
          else:
            excel_file = pd.ExcelFile(archivo)
            sheet_name = (
                "Control paquetes HN"
                if "Control paquetes HN" in excel_file.sheet_names
                else 0
            )
            df_temp = pd.read_excel(archivo, sheet_name=sheet_name)

          df_temp = _normalizar_columnas(df_temp)

          # Asegurar que existan las 4 columnas requeridas
          for col in columnas_req:
            if col not in df_temp.columns:
              df_temp[col] = 0.0 if col == "Valor impuestos" else ""

          df_temp = df_temp[columnas_req]
          # Quitar filas donde tanto Package Number como Tracking Number estén vacíos
          df_temp = df_temp.dropna(
              subset=["Package Number", "Tracking Number"], how="all"
          )
          lista_dfs.append(df_temp)
        except Exception as e:
          errores_archivos.append(f"{archivo.name}: {e}")

      if errores_archivos:
        for err in errores_archivos:
          st.error(f"Error leyendo {err}")

      if lista_dfs:
        df_total = pd.concat(lista_dfs, ignore_index=True)
        st.success(
            f"✅ Lectura completa: **{len(df_total)}** registros válidos listos"
            f" desde {len(lista_dfs)} archivo(s)."
        )
        st.dataframe(df_total.head(10), use_container_width=True)

        if st.button(
            "💾 Procesar y Subir Todos los Archivos a la Base de Datos",
            type="primary",
            key="btn_upload_multi",
        ):
          with st.spinner(
              f"Subiendo {len(df_total)} registros a la base de datos..."
          ):
            ok, msg = guardar_base_tracking_2(df_total)
            if ok:
              st.success(f"✅ ¡Éxito! {msg}")
              st.balloons()
              time.sleep(2)
              st.rerun()
            else:
              st.error(f"Error al subir: {msg}")

  # --- PESTAÑA 3: GESTIONAR ---
  with t3:
    st.subheader("Bases Maestras Registradas")

    df_summary = obtener_resumen_bases_2()

    if df_summary.empty:
      st.info("No hay datos registrados en la tabla secundaria.")
    else:
      st.dataframe(
          df_summary,
          column_config={
              "invoice": "Máster",
              "cantidad": st.column_config.NumberColumn(
                  "Cantidad Registros", format="%d"
              ),
              "fecha_creacion": st.column_config.DatetimeColumn(
                  "Última Actualización", format="DD/MM/YYYY HH:mm"
              ),
          },
          use_container_width=True,
      )

      st.divider()
      st.write("🗑️ **Eliminar Registro por Máster**")
      st.caption(
          "Si eliminas un máster, se borrarán todos sus trackings asociados de"
          " la base de datos."
      )

      list_inv = df_summary["invoice"].tolist()
      sel_del = st.selectbox(
          "Seleccionar Máster a Eliminar", list_inv, key="sel_del_2"
      )

      if st.button("Eliminar Base Seleccionada", type="primary", key="btn_del_2"):
        if eliminar_base_invoice_2(sel_del):
          st.success(f"Máster {sel_del} eliminado correctamente.")
          time.sleep(1)
          st.rerun()
        else:
          st.error("Error al eliminar.")
