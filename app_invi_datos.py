"""Ejecutar: python -m streamlit run app_invi_datos.py"""
import streamlit as st
from invi_panel import mostrar_panel_invi
st.set_page_config(page_title='HipotecaBot · Panel INVI',page_icon='🏠',layout='wide')
mostrar_panel_invi()
