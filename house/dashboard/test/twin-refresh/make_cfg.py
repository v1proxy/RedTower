# The card configuration and states for the headless check, from the repository's own card configuration.
import json, os
here = os.path.dirname(os.path.abspath(__file__))
c = json.load(open(os.path.join(here, '..', '..', '..', 'floorplan', 'card', 'card_config.json')))
c.update(path='/', objfile='redtower.glb', entities=[], object_groups=[], ortho_half_height=760, ortho_half_width=940,
         camera_position={'x': 1313, 'y': 1686, 'z': 1023}, camera_target={'x': 158, 'y': 531, 'z': -132},
         style='overflow: hidden; width: auto; height: 100%; position: relative;')
c.pop('zoom_areas', None)
json.dump(c, open(os.path.join(here, 'cfg.json'), 'w'))
json.dump({'weather.forecast_home': {'entity_id': 'weather.forecast_home', 'state': 'cloudy', 'attributes': {}},
           'sun.sun': {'entity_id': 'sun.sun', 'state': 'above_horizon', 'attributes': {'elevation': 30, 'azimuth': 200, 'rising': False}},
           'zone.home': {'entity_id': 'zone.home', 'state': '2', 'attributes': {}}}, open(os.path.join(here, 'st.json'), 'w'))
