# burundi_geo

Burundi's provinces, communes, zones and collines for Dart and Flutter, with the 2024 population per province and commune and a point lookup: give it a GPS position and it returns the colline, zone, commune and province that hold it.

Data and licence: see the [burundi-map](https://github.com/Blixy4/burundi-map) repository. Created and maintained by [Blixy4](https://github.com/Blixy4).

![Burundi's 5 provinces with their 2024 census population](https://raw.githubusercontent.com/Blixy4/burundi-map/main/docs/images/map-provinces.png)

## Install

```
dart pub add burundi_geo
```

In a Flutter app, use `flutter pub add burundi_geo`.

## Use

```dart
import 'package:burundi_geo/burundi_geo.dart';

final geo = await BurundiGeo.fetch();           // downloads burundi-geo.json from GitHub

geo.provinces.first.population;                  // 2052261
geo.byId('BJ-C10')!.population;                  // 927907 (commune Ntahangwa)
geo.find('Gitega', level: AreaLevel.province);   // the province, not the commune
geo.byId('GT-C03')!.children;                    // zones of Gitega commune
geo.search('bisinde');                           // every area with that name

final chain = geo.locate(-3.3822, 29.3644);      // province > commune > zone > colline
print(chain.map((a) => a.name).join(' > '));
```

### In a Flutter app without internet

Copy `burundi-geo.json` into your app's assets, list it in `pubspec.yaml`, then:

```dart
final text = await rootBundle.loadString('assets/burundi-geo.json');
final geo = BurundiGeo.fromString(text);
```

The file is about 5.6 MB. Parse it once and keep the object.

### Old (pre-2025) communes

```dart
final former = await FormerAreas.fetch();
former.find('Bisoro').single.now;   // Successor(GT-C07, Mwaro, 0.984)
```

## Notes

- Boundaries are simplified for display. Do not use them for surveying or legal purposes.
- `locate` checks bounding boxes first, so a lookup takes a few milliseconds.
- If no named colline covers the exact point, `locate` returns the chain down to the deepest area that does.
