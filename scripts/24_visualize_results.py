"""
Create an interactive map of recommended pharmacy locations.
"""

from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parent.parent
sys.path.append(str(ROOT))

import folium
import json
import geopandas as gpd
import pandas as pd
import config.app_config as app_config

from folium.plugins import HeatMap


BEST_AREAS = (
    ROOT
    / "data"
    / "processed"
    / "best_areas.geojson"
)

MASTER_DATABASE = (
    ROOT
    / "data"
    / "processed"
    / "master_database.geojson"
)

ROADS = (
    ROOT
    / "data"
    / "processed"
    / "roads_clean.geojson"
)

POPULATION = (
    ROOT
    / "data"
    / "processed"
    / "population_heatmap.geojson"
)

OUTPUT_MAP = (
    ROOT
    / "outputs"
    / "PLI_candidate_locations_map.html"
)

MAP_CENTER = app_config.MAP_CENTER
MAP_ZOOM = app_config.MAP_ZOOM


def main():

    print("=" * 60)
    print("Creating Interactive Map")
    print("=" * 60)

    # -------------------------------------------------
    # Load datasets
    # -------------------------------------------------

    candidates = gpd.read_file(BEST_AREAS)

    candidates = (
        candidates
        .sort_values(
            "final_score",
            ascending=False,
        )
        .reset_index(drop=True)
    )

    facilities = gpd.read_file(
        MASTER_DATABASE
    )

    roads = (
        gpd.read_file(ROADS)[
            [
                "geometry",
                "road_type",
                "road_weight",
            ]
        ]
        .copy()
        .to_crs(app_config.OUTPUT_CRS)
    )

    population = (
        gpd.read_file(
            POPULATION
        )
        .to_crs(app_config.OUTPUT_CRS)
    )

    # -------------------------------------------------
    # Create base map
    # -------------------------------------------------

    m = folium.Map(
        location=MAP_CENTER,
        zoom_start=MAP_ZOOM,
        tiles="OpenStreetMap",
    )

    # =================================================
    # Roads
    # =================================================

    # Dedicated pane keeps roads visible in Road Network Only mode.
    m.get_root().html.add_child(
        folium.Element(
            f"""
            <script>
                {m.get_name()}.createPane('roadPane');
                {m.get_name()}.getPane('roadPane').style.zIndex = 450;
            </script>
            """
        )
    )

    road_layer = folium.FeatureGroup(
        name="Road Network",
        show=False,
    )

    folium.GeoJson(
        roads,
        pane="roadPane",
        style_function=lambda _: {
            "color": "#555555",
            "weight": 1.2,
            "opacity": 0.85,
        },
    ).add_to(road_layer)

    road_layer.add_to(m)

    # =================================================
    # Population Heatmap
    # =================================================

    population_layer = folium.FeatureGroup(
        name="Population Density",
        show=False,
    )

    heat_data = [
        [
            row.geometry.y,
            row.geometry.x,
            row.population,
        ]
        for row in population.itertuples()
        if row.population > 0
    ]

    HeatMap(
        heat_data,
        radius=18,
        blur=15,
        min_opacity=0.20,
        max_zoom=18,
    ).add_to(population_layer)

    population_layer.add_to(m)

    # =================================================
    # Pharmacies
    # =================================================

    pharmacy_layer = folium.FeatureGroup(
        name="Existing Pharmacies",
        show=True,
    )

    # =================================================
    # Healthcare
    # =================================================

    healthcare_layer = folium.FeatureGroup(
        name="Healthcare Facilities",
        show=True,
    )

    colors = {
        "Doctor": "#8ecae6",
        "Clinic": "#219ebc",
        "Hospital": "#023047",
        "Pharmacy": "#dd0000",
    }

    for facility in facilities.itertuples():

        popup = folium.Popup(
            f"""
            <b>{facility.name}</b><br>
            Type: {facility.type}
            """,
            max_width=250,
        )

        marker = folium.CircleMarker(
            [
                facility.geometry.y,
                facility.geometry.x,
            ],
            radius=4,
            color=colors.get(
                facility.type,
                "black",
            ),
            fill=True,
            fill_color=colors.get(
                facility.type,
                "black",
            ),
            fill_opacity=0.95,
            popup=popup,
        )

        if facility.type == "Pharmacy":

            marker.add_to(
                pharmacy_layer
            )

        else:

            marker.add_to(
                healthcare_layer
            )

    pharmacy_layer.add_to(m)
    healthcare_layer.add_to(m)

    # =================================================
    # Candidates
    # =================================================

    candidate_layer = folium.FeatureGroup(
        name="Recommended Pharmacy Locations",
        show=True,
    )

    # =================================================
    # Candidate Quick Comparison Layer
    # =================================================

    candidate_comparison_layer = folium.FeatureGroup(
        name="Candidate Quick Comparison",
        show=False,
    )    

    # =================================================
    # Recommended Candidate Locations
    # =================================================

    CONFIG_FILE = (
        ROOT
        / "config"
        / "scoring.json"
    )

    with open(
        CONFIG_FILE,
        encoding="utf8",
    ) as f:
        settings = json.load(f)

    weights = settings["normalization"]

    prescription_weight = (
        weights["prescription_weight"]
    )

    competition_weight = (
        weights["competition_weight"]
    )

    population_weight = (
        weights["population_weight"]
    )

    road_weight = (
        weights["road_weight"]
    )

    candidate_markers = []

    for idx, candidate in enumerate(
        candidates.itertuples()
    ):

        rank = idx + 1

        # -------------------------------------------------
        # Rank color
        # -------------------------------------------------

        if idx < 20:
            color = "#00441b"

        elif idx < 40:
            color = "#1b7837"

        elif idx < 60:
            color = "#5aae61"

        elif idx < 80:
            color = "#a6d96a"

        else:
            color = "#d9f0d3"

        # -------------------------------------------------
        # Popup
        # -------------------------------------------------

        popup = folium.Popup(
            f"""
            <div style="width:320px;font-size:12px;">

            <h3>{candidate.candidate_id}</h3>

            <b>Rank:</b> {rank}<br>
            <b>Final Weighted Score:</b>
            {candidate.final_score:.2f}

            <hr>

            <b>Score Details (0-100):</b>

            <table style="width:100%; border-collapse:collapse;">

            <tr>
                <th align="left">Criterion</th>
                <th align="right">Score</th>
                <th align="right">Weight</th>
            </tr>

            <tr>
                <td>Prescription</td>
                <td align="right">
                    {candidate.prescription_norm:.1f}
                </td>
                <td align="right">
                    {prescription_weight:.0%}
                </td>
            </tr>

            <tr>
                <td>Competition</td>
                <td align="right">
                    -{candidate.competition_norm:.1f}
                </td>
                <td align="right">
                    -{competition_weight:.0%}
                </td>
            </tr>

            <tr>
                <td>Population</td>
                <td align="right">
                    {candidate.population_norm:.1f}
                </td>
                <td align="right">
                    {population_weight:.0%}
                </td>
            </tr>

            <tr>
                <td>Road</td>
                <td align="right">
                    {candidate.road_norm:.1f}
                </td>
                <td align="right">
                    {road_weight:.0%}
                </td>
            </tr>

            </table>

            <hr>

            <b>Main Driver:</b>
            {candidate.main_reason}<br>

            <b>Road Type:</b>
            {candidate.road_type}<br>

            <b>Population (n):</b>
            {candidate.population:,.0f}<br>

            <hr>

            <b>Raw Values</b><br>

            Prescription:
            {candidate.prescription_score:.1f}<br>

            Competition:
            {candidate.competition_score:.1f}<br>

            Population:
            {candidate.population_score:.1f}<br>

            Road:
            {candidate.road_score:.1f}

            <br>

            </div>
            """,
            max_width=360,
        )

        # -------------------------------------------------
        # Candidate marker
        # -------------------------------------------------

        candidate_marker = folium.CircleMarker(
            [
                candidate.geometry.y,
                candidate.geometry.x,
            ],
            radius=7,
            color=color,
            fill=True,
            fill_color=color,
            fill_opacity=0.95,
            weight=2,
            popup=popup,
        )

        candidate_marker.add_to(
            candidate_layer
        )

        # -------------------------------------------------
        # Quick Comparison Label
        # -------------------------------------------------

        comparison_html = f"""
        <div class="pli-candidate-quick-label">
            <div class="pli-candidate-rank">
                Rank {rank}
            </div>

            <div>
                Score:
                {candidate.final_score:.2f}
            </div>

            <div>
                Main Driver:
                {candidate.main_reason}
            </div>
        </div>
        """

        comparison_marker = folium.Marker(
            [
                candidate.geometry.y,
                candidate.geometry.x,
            ],
            icon=folium.DivIcon(
                html=comparison_html,
            ),
        )

        comparison_marker.add_to(
            candidate_comparison_layer
        )        

        candidate_markers.append(
            {
                "rank": rank,
                "candidate_id": candidate.candidate_id,
                "lat": candidate.geometry.y,
                "lon": candidate.geometry.x,
                "marker_js": candidate_marker.get_name(),
            }
        )

    candidate_layer.add_to(m)
    candidate_comparison_layer.add_to(m)

    # =================================================
    # Interactive Sidebar
    # =================================================

    map_name = m.get_name()

    rank_buttons = ""

    for item in candidate_markers:

        rank = item["rank"]

        if rank <= 20:
            rank_color = "#00441b"

        elif rank <= 40:
            rank_color = "#1b7837"

        elif rank <= 60:
            rank_color = "#5aae61"

        elif rank <= 80:
            rank_color = "#a6d96a"

        else:
            rank_color = "#d9f0d3"

        rank_buttons += f"""
        <button
            class="pli-rank-button"
            onclick="
                document
                    .querySelectorAll('.pli-rank-button')
                    .forEach(function(btn) {{
                        btn.classList.remove('active');
                    }});

                this.classList.add('active');

                {map_name}.panTo(
                    [{item['lat']}, {item['lon']}]
                );

                {item['marker_js']}.openPopup();
            "
        >
        

            <span style="
                display:inline-block;
                width:10px;
                height:10px;
                border-radius:50%;
                background:{rank_color};
                margin-right:6px;
            "></span>

            <b>Rank {rank}</b>
            ({item['candidate_id']})

        </button>
        """

    # =================================================
    # Sidebar HTML
    # =================================================

    sidebar = f"""
    <style>

    /* Black-and-white basemap mode */
    .pli-grayscale-basemap .leaflet-tile-pane {{
        filter: grayscale(100%) brightness(1.04) contrast(0.92);
    }}

    /* Road-only mode: hide the basemap and all overlays except roads */
    .pli-road-only .leaflet-tile-pane,
    .pli-road-only .leaflet-overlay-pane,
    .pli-road-only .leaflet-marker-pane,
    .pli-road-only .leaflet-shadow-pane,
    .pli-road-only .leaflet-tooltip-pane,
    .pli-road-only .leaflet-popup-pane {{
        display: none !important;
    }}

    .pli-road-only .leaflet-road-pane {{
        display: block !important;
    }}

    /* ================================================
       Sidebar toggle button
       ================================================ */

    #pli-sidebar-toggle {{
        position: fixed;

        top: 30px;
        left: 55px;

        z-index: 10001;

        background: white;

        /* border: 2px solid #555; */
        border-radius: 6px;

        padding: 9px 12px;

        font-size: 14px;

        cursor: pointer;

        box-shadow:
            0 2px 8px rgba(0,0,0,0.25);
    }}


    /* ================================================
       Sidebar
       ================================================ */

    #pli-sidebar {{

        position: fixed;

        top: 80px;
        left: 10px;

        width: 340px;

        height: calc(100vh - 100px);

        background:
            rgba(255,255,255,0.98);

        z-index: 10000;

        box-shadow:
            3px 0 10px rgba(0,0,0,0.25);

        transition:
            transform 0.3s ease;

        transform: translateX(0);

        overflow-y: auto;

        padding: 15px;

        box-sizing: border-box;

        font-family: Arial, sans-serif;

        font-size: 13px;
    }}


    /* Closed state */

    #pli-sidebar.closed {{

        transform:
            translateX(-110%);
    }}


    /* ================================================
       Sidebar headings
       ================================================ */

    #pli-sidebar h3 {{

        margin-top: 5px;
        margin-bottom: 10px;
    }}


    #pli-sidebar h4 {{

        margin-top: 15px;
        margin-bottom: 8px;
        background-color: #f2f2f2;
        padding: 5px;
        border-radius: 5px;        
    }}


    /* ================================================
       Sections
       ================================================ */

    .pli-section {{

        border-bottom:
            1px solid #ddd;

        padding-bottom:
            12px;

        margin-bottom:
            12px;
    }}


    /* ================================================
       Layer buttons
       ================================================ */

    .pli-layer-button {{

        width:100%;

        margin:2px 0;

        padding:6px 8px;

        border:1px solid #ccc;

        border-radius:4px;

        background:white;

        text-align:left;

        cursor:pointer;

        font-size:12px;

        transition:
            background-color 0.15s ease,
            border-color 0.15s ease,
            color 0.15s ease;
    }}


    .pli-layer-button:hover {{

        background:#f0f0f0;
    }}


    .pli-layer-button.active {{

        background:#e8f5e9;

        border-color:#2e7d32;

        color:#1b5e20;

        font-weight:bold;
    }}

    /* ================================================
    Candidate Quick Comparison Labels
    ================================================ */

    .pli-candidate-quick-label {{
        background: rgba(255,255,255,0.95);
        border: 1px solid #777;
        border-radius: 5px;
        padding: 4px 7px;
        font-family: Arial, sans-serif;
        font-size: 10px;
        line-height: 1.25;
        color: #222;
        box-shadow: 0 1px 4px rgba(0,0,0,0.25);
        white-space: nowrap;
        width: 130px;
        text-align: center;
        transform: translate(-50%, -110%);
        margin-bottom: 8px;
    }}

    .pli-candidate-rank {{
        font-weight: bold;
        font-size: 11px;
        margin-bottom: 2px;
    }}   

    /* ================================================
       Ranking list
       ================================================ */

    .pli-rank-button {{

        width:100%;

        margin:2px 0;

        padding:5px 8px;

        text-align:left;

        border:1px solid #ddd;

        border-radius:4px;

        background:white;

        cursor:pointer;

        font-size:12px;

        transition:
            background-color 0.15s ease,
            border-color 0.15s ease,
            box-shadow 0.15s ease;
    }}


    .pli-rank-button:hover {{

        background:#f0f0f0;

        border-color:#aaa;
    }}


    .pli-rank-button.active {{

        background:#e8f5e9;

        border-color:#2e7d32;

        box-shadow:
            inset 4px 0 0 #2e7d32;

        font-weight:bold;
    }}       

    #pli-ranking-list {{

        max-height: 430px;

        overflow-y: auto;

        padding-right: 3px;
    }}


    </style>


    <!-- =============================================
         Toggle button
         ============================================= -->

    <button
        id="pli-sidebar-toggle"
        onclick="
            const sidebar =
                document.getElementById('pli-sidebar');

            sidebar.classList.toggle('closed');

            const isClosed =
                sidebar.classList.contains('closed');

            this.innerHTML =
                isClosed
                ? '☰ Rankings & Legend'
                : '✕ Close Panel';
        "
    >
        ✕ Close Panel
    </button>


    <!-- =============================================
         Sidebar
         ============================================= -->

    <div id="pli-sidebar">


        <!-- =========================================
             Title
             ========================================= -->

        <h3>
            Pharmacy Location Intelligence (PLI)
        </h3>


        <!-- =========================================
             Documentation
             ========================================= -->

        <div class="pli-section">

            <a
                href="https://github.com/bouzarjomehr/PLI"
                target="_blank"
                rel="noopener noreferrer"
            >
                📄 Project Documentation & Source Code
            </a>

        </div>


        <!-- =========================================
             Legend
             ========================================= -->

        <div class="pli-section">

            <h4>
                Candidates Legends
            </h4>


            <div>
                <span style="
                    color:#00441b;
                    font-size:18px;
                ">●</span>
                Rank 1–20
            </div>


            <div>
                <span style="
                    color:#1b7837;
                    font-size:18px;
                ">●</span>
                Rank 21–40
            </div>


            <div>
                <span style="
                    color:#5aae61;
                    font-size:18px;
                ">●</span>
                Rank 41–60
            </div>


            <div>
                <span style="
                    color:#a6d96a;
                    font-size:18px;
                ">●</span>
                Rank 61–80
            </div>


            <div>
                <span style="
                    color:#d9f0d3;
                    font-size:18px;
                ">●</span>
                Rank 81–100
            </div>


            <h4>
                Healthcare Facilities Legends
            </h4>


            <div>
                <span style="
                    color:#023047;
                    font-size:18px;
                ">●</span>
                Hospital
            </div>


            <div>
                <span style="
                    color:#219ebc;
                    font-size:18px;
                ">●</span>
                Clinic
            </div>


            <div>
                <span style="
                    color:#8ecae6;
                    font-size:18px;
                ">●</span>
                Doctor
            </div>


            <div>
                <span style="
                    color:#dd0000;
                    font-size:18px;
                ">●</span>
                Pharmacy
            </div>


            <br>


            <div>
                🔥 Heatmap = Population Density
            </div>

        </div>


        <!-- =========================================
             Layer Controls
             ========================================= -->

        <div class="pli-section">

            <h4>
                Map Layers
            </h4>


            <button
                id="pli-grayscale-toggle"
                class="pli-layer-button"
                onclick="
                    const mapContainer = {map_name}.getContainer();
                    mapContainer.classList.toggle('pli-grayscale-basemap');
                    this.classList.toggle('active');
                "
            >
                ◐ Black & White Map
            </button>

            <button
                id="pli-road-only-toggle"
                class="pli-layer-button"
                onclick="
                    const mapContainer = {map_name}.getContainer();
                    const roadOnly = mapContainer.classList.contains('pli-road-only');

                    if (!roadOnly) {{
                        window.pliRoadOnlyPreviousLayers = [
                            {population_layer.get_name()},
                            {pharmacy_layer.get_name()},
                            {healthcare_layer.get_name()},
                            {candidate_layer.get_name()},
                            {candidate_comparison_layer.get_name()}
                        ].filter(function(layer) {{
                            return {map_name}.hasLayer(layer);
                        }});

                        [
                            {population_layer.get_name()},
                            {pharmacy_layer.get_name()},
                            {healthcare_layer.get_name()},
                            {candidate_layer.get_name()},
                            {candidate_comparison_layer.get_name()}
                        ].forEach(function(layer) {{
                            if ({map_name}.hasLayer(layer)) {{
                                {map_name}.removeLayer(layer);
                            }}
                        }});

                        if (!{map_name}.hasLayer({road_layer.get_name()})) {{
                            {road_layer.get_name()}.addTo({map_name});
                        }}

                        mapContainer.classList.add('pli-road-only');
                        mapContainer.classList.remove('pli-grayscale-basemap');
                        document.getElementById('pli-grayscale-toggle').classList.remove('active');
                        this.classList.add('active');
                    }} else {{
                        mapContainer.classList.remove('pli-road-only');

                        if ({map_name}.hasLayer({road_layer.get_name()})) {{
                            {map_name}.removeLayer({road_layer.get_name()});
                        }}

                        (window.pliRoadOnlyPreviousLayers || []).forEach(function(layer) {{
                            layer.addTo({map_name});
                        }});

                        window.pliRoadOnlyPreviousLayers = [];
                        this.classList.remove('active');
                    }}

                    setTimeout(function() {{
                        {map_name}.invalidateSize();
                    }}, 100);
                "
            >
                🛣 Road Network Only
            </button>

            <button
                class="pli-layer-button"
                onclick="
                    if ({map_name}.hasLayer(
                        {population_layer.get_name()}
                    )) {{

                        {map_name}.removeLayer(
                            {population_layer.get_name()}
                        );

                        this.classList.remove('active');

                    }} else {{

                        {population_layer.get_name()}.addTo(
                            {map_name}
                        );

                        this.classList.add('active');
                    }}
                "
            >
                👥 Population Density
            </button>


            <button
                class="pli-layer-button active"
                onclick="
                    if ({map_name}.hasLayer(
                        {pharmacy_layer.get_name()}
                    )) {{

                        {map_name}.removeLayer(
                            {pharmacy_layer.get_name()}
                        );

                        this.classList.remove('active');

                    }} else {{

                        {pharmacy_layer.get_name()}.addTo(
                            {map_name}
                        );

                        this.classList.add('active');
                    }}
                "
            >
                💊 Existing Pharmacies
            </button>


            <button
                class="pli-layer-button active"
                onclick="
                    if ({map_name}.hasLayer(
                        {healthcare_layer.get_name()}
                    )) {{

                        {map_name}.removeLayer(
                            {healthcare_layer.get_name()}
                        );

                        this.classList.remove('active');

                    }} else {{

                        {healthcare_layer.get_name()}.addTo(
                            {map_name}
                        );

                        this.classList.add('active');
                    }}
                "
            >
                🏥 Healthcare Facilities
            </button>


            <button
                class="pli-layer-button active"
                onclick="
                    if ({map_name}.hasLayer(
                        {candidate_layer.get_name()}
                    )) {{

                        {map_name}.removeLayer(
                            {candidate_layer.get_name()}
                        );

                        this.classList.remove('active');

                    }} else {{

                        {candidate_layer.get_name()}.addTo(
                            {map_name}
                        );

                        this.classList.add('active');
                    }}
                "
            >
                📍 Recommended Candidates
            </button>

            <button
                class="pli-layer-button"
                onclick="
                    if ({map_name}.hasLayer(
                        {candidate_comparison_layer.get_name()}
                    )) {{

                        {map_name}.removeLayer(
                            {candidate_comparison_layer.get_name()}
                        );

                        this.classList.remove('active');

                    }} else {{

                        {candidate_comparison_layer.get_name()}.addTo(
                            {map_name}
                        );

                        this.classList.add('active');
                    }}
                "
            >
                ⚖️ Candidates Quick Comparison
            </button>            

        </div>


        <!-- =========================================
             Rankings
             ========================================= -->

        <div class="pli-section">

            <h4>
                Candidates Ranking
            </h4>


            <div style="
                color:#666;
                margin-bottom:8px;
            ">
                Click a rank to move to the candidate
                and open its details.
            </div>


            <div id="pli-ranking-list">

                {rank_buttons}

            </div>

        </div>


    </div>
    """

    m.get_root().html.add_child(
        folium.Element(sidebar)
    )

    # -------------------------------------------------
    # Save
    # -------------------------------------------------

    OUTPUT_MAP.parent.mkdir(
        parents=True,
        exist_ok=True,
    )

    m.save(OUTPUT_MAP)

    print()
    print("Saved:")
    print(OUTPUT_MAP)


if __name__ == "__main__":
    main()