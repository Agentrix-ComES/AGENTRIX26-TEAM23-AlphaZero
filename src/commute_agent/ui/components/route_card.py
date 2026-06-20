"""Streamlit component: route summary card."""

from __future__ import annotations

import streamlit as st


def render_route_card(route: dict | None, title: str = "Planned Route") -> None:
    """Render a compact train journey card."""
    if not route:
        return

    with st.container(border=True):
        st.markdown(f"**{title}**")
        col1, col2, col3 = st.columns(3)
        col1.metric("Train", route.get("train_id", "—"))
        col2.metric("Departs", route.get("departure_times", ["—"])[0])
        col3.metric("Arrives", route.get("arrival_times", ["—"])[-1])

        stations = route.get("stations", [])
        if stations:
            st.caption(" → ".join(stations))

        if route.get("train_type"):
            st.caption(f"Service type: {route['train_type']}")
