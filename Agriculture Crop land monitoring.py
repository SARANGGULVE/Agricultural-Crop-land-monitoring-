import ee
import geemap
from datetime import datetime, timedelta
import json
import ipywidgets as widgets
from IPython.display import display, clear_output
from ipyleaflet import WidgetControl, LegendControl
from ipywidgets import HTML

# Initialize Earth Engine
ee.Authenticate()
ee.Initialize(project="ee-saranggulve82")

# Load GeoJSON AOIs
with open("/content/merged_output.geojson", encoding='utf-8') as f:
    geojson_data = json.load(f)

plot_dict = {}
for feature in geojson_data['features']:
    name = feature['properties'].get('Name', 'Unnamed')
    geom_type = feature['geometry']['type']
    coords = feature['geometry']['coordinates']
    if geom_type == "Polygon":
        coords_2d = [[[lon, lat] for lon, lat, *_ in ring] for ring in coords]
        geom = ee.Geometry.Polygon(coords_2d)
    elif geom_type == "MultiPolygon":
        all_coords = []
        for polygon in coords:
            coords_2d = [[[lon, lat] for lon, lat, *_ in ring] for ring in polygon]
            all_coords.append(coords_2d)
        geom = ee.Geometry.MultiPolygon(all_coords)
    else:
        continue
    plot_dict[name] = geom

# Date setup
today = datetime.today()
last_7_dates = [(today - timedelta(days=i)).strftime('%Y-%m-%d') for i in range(7)]
last_7_dates.reverse()

# Visualization Parameters
indexVisParams = {
    'NDVI': {
        'min': -0.1, 'max': 1,
        'palette': ['#640000','#ff0000','#ADFF2F','#00c800','#006400']
    },
    'NDMI': {
        'min': -0.2, 'max': 1,
        'palette': ['#8B0000','#FFA500','#FFFF00','#00FFFF','#0000FF']
    },
    'NDWI': {
        'min': -0.8, 'max': 0.8,
        'palette': ['#F4A460','#8add60','#66FFCC','#CCFFCC','#0000FF']
    }
}

# Filter S2 and Add Indices
def filter_s2(collection, start, end, aoi):
    return (collection
            .filterBounds(aoi)
            .filterDate(start, end)
            .filter(ee.Filter.lt('CLOUDY_PIXEL_PERCENTAGE', 20)))

def addIndices(image):
    ndvi = image.normalizedDifference(['B8', 'B4']).rename('NDVI')
    ndwi = image.normalizedDifference(['B3', 'B8']).rename('NDWI')
    ndmi = image.normalizedDifference(['B8', 'B11']).rename('NDMI')
    return image.addBands([ndvi, ndwi, ndmi])

def safe_median(collection):
    return ee.Image(ee.Algorithms.If(
        collection.size().gt(0),
        collection.median(),
        ee.Image.constant([0, 0, 0]).rename(['NDVI','NDWI','NDMI']).toFloat()
    ))

# UI Elements
combo = widgets.Combobox(
    placeholder='Type to search plot...',
    options=list(plot_dict.keys()),
    description='Plot Name:',
    ensure_option=True,
    layout=widgets.Layout(width='70%'),
    style={'description_width':'initial'}
)

date_ribbon = widgets.ToggleButtons(
    options=last_7_dates,
    description='Select End Date:',
    layout=widgets.Layout(width='100%'),
    style={'description_width':'initial'}
)

output = widgets.Output()

# Create gradient legend

def classify_and_print(index_name, image, aoi):
    print(f"\n--- {index_name} Classification ---")

    # Classification based on Index
    if index_name == 'NDVI':
        classified = (
            image.select('NDVI')
            .where(image.select('NDVI').gte(0.95), 1)
            .where(image.select('NDVI').gte(0.90).And(image.select('NDVI').lt(0.95)), 2)
            .where(image.select('NDVI').gte(0.85).And(image.select('NDVI').lt(0.90)), 3)
            .where(image.select('NDVI').gte(0.80).And(image.select('NDVI').lt(0.85)), 4)
            .where(image.select('NDVI').gte(0.75).And(image.select('NDVI').lt(0.80)), 5)
            .where(image.select('NDVI').gte(0.70).And(image.select('NDVI').lt(0.75)), 6)
            .where(image.select('NDVI').gte(0.65).And(image.select('NDVI').lt(0.70)), 7)
            .where(image.select('NDVI').gte(0.60).And(image.select('NDVI').lt(0.65)), 8)
            .where(image.select('NDVI').gte(0.55).And(image.select('NDVI').lt(0.60)), 9)
            .where(image.select('NDVI').gte(0.50).And(image.select('NDVI').lt(0.55)), 10)
            .where(image.select('NDVI').gte(0.45).And(image.select('NDVI').lt(0.50)), 11)
            .where(image.select('NDVI').gte(0.40).And(image.select('NDVI').lt(0.45)), 12)
            .where(image.select('NDVI').gte(0.35).And(image.select('NDVI').lt(0.40)), 13)
            .where(image.select('NDVI').gte(0.30).And(image.select('NDVI').lt(0.35)), 14)
            .where(image.select('NDVI').gte(0.25).And(image.select('NDVI').lt(0.30)), 15)
            .where(image.select('NDVI').gte(0.20).And(image.select('NDVI').lt(0.25)), 16)
            .where(image.select('NDVI').gte(0.15).And(image.select('NDVI').lt(0.20)), 17)
            .where(image.select('NDVI').gte(0.10).And(image.select('NDVI').lt(0.15)), 18)
            .where(image.select('NDVI').gte(0.05).And(image.select('NDVI').lt(0.10)), 19)
            .where(image.select('NDVI').lt(0.05), 20)
        )
        labels = {
            1: 'Overgrowth 0.95–1.00',
            2: 'Overgrowth 0.90–0.95',
            3: 'Overgrowth 0.85–0.90',
            4: 'Overgrowth 0.80–0.85',
            5: 'Overgrowth 0.75–0.80',
            6: 'Overgrowth 0.70–0.75',
            7: 'Healthy 0.65–0.70',
            8: 'Healthy 0.60–0.65',
            9: 'Healthy 0.55–0.60',
            10: 'Healthy 0.50–0.55',
            11: 'Healthy 0.45–0.50',
            12: 'Healthy 0.40–0.45',
            13: 'Moderate 0.35–0.40',
            14: 'Moderate 0.30–0.35',
            15: 'Moderate 0.25–0.30',
            16: 'Stressed 0.20–0.25',
            17: 'Stressed 0.15–0.20',
            18: 'Stressed 0.10–0.15',
            19: 'Barren 0.05–0.10',
            20: 'Barren -1–0.05',
        }

    elif index_name == 'NDMI':
        classified = (
            image.select('NDMI')
            .where(image.select('NDMI').gte(0.90), 1)
            .where(image.select('NDMI').gte(0.80).And(image.select('NDMI').lt(0.90)), 2)
            .where(image.select('NDMI').gte(0.70).And(image.select('NDMI').lt(0.80)), 3)
            .where(image.select('NDMI').gte(0.60).And(image.select('NDMI').lt(0.70)), 4)
            .where(image.select('NDMI').gte(0.50).And(image.select('NDMI').lt(0.60)), 5)
            .where(image.select('NDMI').gte(0.40).And(image.select('NDMI').lt(0.50)), 6)
            .where(image.select('NDMI').gte(0.30).And(image.select('NDMI').lt(0.40)), 7)
            .where(image.select('NDMI').gte(0.20).And(image.select('NDMI').lt(0.30)), 8)
            .where(image.select('NDMI').gte(0.10).And(image.select('NDMI').lt(0.20)), 9)
            .where(image.select('NDMI').gte(0.00).And(image.select('NDMI').lt(0.10)), 10)
            .where(image.select('NDMI').gte(-0.10).And(image.select('NDMI').lt(0.00)), 11)
            .where(image.select('NDMI').gte(-0.20).And(image.select('NDMI').lt(-0.10)), 12)
            .where(image.select('NDMI').gte(-0.30).And(image.select('NDMI').lt(-0.20)), 13)
            .where(image.select('NDMI').gte(-0.40).And(image.select('NDMI').lt(-0.30)), 14)
            .where(image.select('NDMI').gte(-0.50).And(image.select('NDMI').lt(-0.40)), 15)
            .where(image.select('NDMI').gte(-0.60).And(image.select('NDMI').lt(-0.50)), 16)
            .where(image.select('NDMI').gte(-0.70).And(image.select('NDMI').lt(-0.60)), 17)
            .where(image.select('NDMI').gte(-0.80).And(image.select('NDMI').lt(-0.70)), 18)
            .where(image.select('NDMI').gte(-0.90).And(image.select('NDMI').lt(-0.80)), 19)
            .where(image.select('NDMI').lt(-0.90), 20)
        )
        labels = {
            1: 'Excess 0.90–1.00',
            2: 'Excess 0.80–0.90',
            3: 'ADEQUATE 0.70–0.80',
            4: 'ADEQUATE 0.60–0.70',
            5: 'ADEQUATE 0.50–0.60',
            6: 'ADEQUATE 0.40–0.50',
            7: 'Sufficient Uptake 0.30–0.40',
            8: 'Sufficient Uptake 0.20–0.30',
            9: 'Less uptake 0.10–0.20',
            10: 'Less uptake 0.00–0.10',
            11: 'Less uptake -0.10–0.00',
            12: 'Less uptake -0.20–-0.10',
            13: 'Dry -0.30–-0.20',
            14: 'Dry -0.40–-0.30',
            15: 'Dry -0.50–-0.40',
            16: 'Dry -0.60–-0.50',
            17: 'Dry -0.70–-0.60',
            18: 'Dry -0.80–-0.70',
            19: 'Dry -0.90–-0.80',
            20: 'Dry -1.00–-0.90',
        }

    elif index_name == 'NDWI':
        classified = (
            image.select('NDWI')
            .where(image.select('NDWI').gte(0.5), 1)
            .where(image.select('NDWI').gte(0.2).And(image.select('NDWI').lt(0.5)), 2)
            .where(image.select('NDWI').gte(0).And(image.select('NDWI').lt(0.2)), 3)
            .where(image.select('NDWI').gte(-0.1).And(image.select('NDWI').lt(0)), 4)
            .where(image.select('NDWI').gte(-0.15).And(image.select('NDWI').lt(-0.1)), 5)
            .where(image.select('NDWI').gte(-0.25).And(image.select('NDWI').lt(-0.15)), 6)
            .where(image.select('NDWI').gte(-0.3).And(image.select('NDWI').lt(-0.25)), 7)
            .where(image.select('NDWI').gte(-0.4).And(image.select('NDWI').lt(-0.3)), 8)
            .where(image.select('NDWI').gte(-0.5).And(image.select('NDWI').lt(-0.4)), 9)
            .where(image.select('NDWI').gte(-0.6).And(image.select('NDWI').lt(-0.5)), 10)
            .where(image.select('NDWI').gte(-0.65).And(image.select('NDWI').lt(-0.6)), 11)
            .where(image.select('NDWI').gte(-0.7).And(image.select('NDWI').lt(-0.65)), 12)
            .where(image.select('NDWI').gte(-0.75).And(image.select('NDWI').lt(-0.7)), 13)
            .where(image.select('NDWI').lt(-0.75), 14)
        )
        labels = {
            1: 'Water Bodies 0.5–0.6',
            2: 'Water Bodies 0.2–0.5',
            3: 'Water Bodies 0–0.2',
            4: 'Shallow Water -0.1–0',
            5: 'Moist Ground -0.15–-0.1',
            6: 'Moist Ground -0.25–-0.15',
            7: 'Moist Ground -0.3–-0.25',
            8: 'Water Stress -0.4–-0.3',
            9: 'Water Stress -0.5–-0.4',
            10: 'Dry Land -0.6–-0.5',
            11: 'Dry Land -0.65–-0.6',
            12: 'Dry Land -0.7–-0.65',
            13: 'Dry Land -0.75–-0.7',
            14: 'Dry Land < -0.75',
        }

    else:
        print(f"{index_name} classification not implemented.")
        return

    # Perform frequency histogram and output class values
    counts = classified.reduceRegion(
        reducer=ee.Reducer.frequencyHistogram(),
        geometry=aoi,
        scale=10,
        maxPixels=1e9
    ).getInfo()

    # Now count the total pixels (flattening the histogram dictionary)
    total_pixels = sum([sum(val.values()) for val in counts.values()])

    # Display classification values
    # Display classification values
    for key, val in counts.items():
        if isinstance(val, dict):  # handle nested structure
            for sub_key, sub_val in val.items():
                label = labels.get(int(float(sub_key)), str(sub_key))
                percentage = (sub_val / total_pixels) * 100
                print(f"{label}: {sub_val} pixels ({percentage:.2f}%)")
        else:
            label = labels.get(int(float(key)), str(key))
            percentage = (val / total_pixels) * 100
            print(f"{label}: {val} pixels ({percentage:.2f}%)")


def update_map(change=None):
    with output:
        clear_output()
        name = combo.value
        if name not in plot_dict:
            print("Please select a valid plot.")
            return

        endDate = date_ribbon.value
        startDate = (datetime.strptime(endDate, '%Y-%m-%d') - timedelta(days=360)).strftime('%Y-%m-%d')
        aoi = plot_dict[name]

        # Process image
        coll = filter_s2(ee.ImageCollection('COPERNICUS/S2_SR'), startDate, endDate, aoi).map(addIndices)
        img = safe_median(coll.select(['NDVI', 'NDWI', 'NDMI'])).clip(aoi)

        centroid = aoi.centroid().coordinates().getInfo()
        m = geemap.Map(center=[centroid[1], centroid[0]], zoom=18, basemap='SATELLITE')

        for idx in ['NDVI', 'NDWI', 'NDMI']:
            m.addLayer(img.select(idx), indexVisParams[idx], f'{idx} (Current)')
            #m.add_control(create_gradient_legend(f"{idx} Gradient", indexVisParams[idx]))

        m.addLayer(aoi, {'color': 'white'}, f'AOI: {name}')
        
        # Classify and print gradient values
        for idx in ['NDVI', 'NDWI', 'NDMI']:
            classify_and_print(idx, img, aoi)

        def handle_mouse_move(**kwargs):
            lat = kwargs.get('coordinates')[1]
            lon = kwargs.get('coordinates')[0]
            coord_label.value = f"Lat: {lat:.4f}, Lon: {lon:.4f}"

        coord_label = HTML(value="Lat: 0.0000, Lon: 0.0000")
        m.on_interaction(handle_mouse_move)
        m.add_control(WidgetControl(widget=coord_label, position="topright"))
        
        display(m)

# Display UI
display(combo, date_ribbon, output)
combo.observe(update_map, names='value')
date_ribbon.observe(update_map, names='value')
