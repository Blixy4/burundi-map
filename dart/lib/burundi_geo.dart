/// Burundi provinces, communes, zones and collines, with a point lookup.
///
/// ```dart
/// final geo = await BurundiGeo.fetch();
/// final chain = geo.locate(-3.3822, 29.3644);
/// print(chain.map((a) => a.name).join(' > '));
/// ```
///
/// Licence: CC BY 3.0 IGO, like the data. Credit: Blixy4, IGEBU, OCHA (HDX).
library burundi_geo;

import 'dart:convert';

import 'package:http/http.dart' as http;

/// Where the data lives.
const String burundiGeoUrl =
    'https://raw.githubusercontent.com/Blixy4/burundi-map/main/burundi-geo.json';

/// Where the old-to-new lookup lives.
const String formerAreasUrl =
    'https://raw.githubusercontent.com/Blixy4/burundi-map/main/former-areas.json';

/// The four administrative levels, from largest to smallest.
enum AreaLevel { province, commune, zone, colline }

/// A point in WGS84 decimal degrees.
class LatLng {
  const LatLng(this.latitude, this.longitude);

  final double latitude;
  final double longitude;

  @override
  String toString() => 'LatLng($latitude, $longitude)';
}

/// Lower case, no accents, letters and digits only.
///
/// "Mukaza", "mukaza" and "MUKAZA" all become "mukaza". Dart has no built in
/// Unicode normalisation, so common accented letters are mapped by hand.
String normalizeName(String text) {
  const from = 'àáâãäåçèéêëìíîïñòóôõöùúûüýÿ';
  const to = 'aaaaaaceeeeiiiinooooouuuuyy';
  final out = StringBuffer();
  for (final rune in text.toLowerCase().runes) {
    var ch = String.fromCharCode(rune);
    final i = from.indexOf(ch);
    if (i >= 0) ch = to[i];
    final code = ch.codeUnitAt(0);
    final isDigit = code >= 48 && code <= 57;
    final isLetter = code >= 97 && code <= 122;
    if (ch.length == 1 && (isDigit || isLetter)) out.write(ch);
  }
  return out.toString();
}

/// One administrative area: a province, commune, zone or colline.
class Area {
  Area._({
    required this.id,
    required this.name,
    required this.level,
    required this.center,
    required List<dynamic> boundary,
    this.parent,
    this.population,
    this.populationYear,
  }) : _boundary = boundary;

  /// Project id such as `BH`, `BH-C01`, `BH-C01-Z01` or `BH-C01-Z01-H01`.
  final String id;
  final String name;
  final AreaLevel level;

  /// A point inside the area.
  final LatLng center;

  /// The area one level up, or null for a province.
  final Area? parent;

  /// 2024 census population (preliminary). Known for provinces and communes,
  /// null for zones and collines.
  final int? population;

  /// The census year of [population].
  final int? populationYear;

  /// The areas one level down. Empty for a colline.
  final List<Area> children = <Area>[];

  // GeoJSON MultiPolygon coordinates: polygons > rings > [longitude, latitude].
  final List<dynamic> _boundary;
  List<double>? _box;

  /// From the province down to this area.
  List<Area> get path => <Area>[...?parent?.path, this];

  /// "Buhumuza > Butaganzwa > Bisinde".
  String get fullName => path.map((a) => a.name).join(' > ');

  List<double> get _bbox {
    var box = _box;
    if (box != null) return box;
    var x0 = double.infinity, y0 = double.infinity;
    var x1 = -double.infinity, y1 = -double.infinity;
    for (final polygon in _boundary) {
      for (final point in (polygon as List)[0] as List) {
        final x = (point[0] as num).toDouble();
        final y = (point[1] as num).toDouble();
        if (x < x0) x0 = x;
        if (x > x1) x1 = x;
        if (y < y0) y0 = y;
        if (y > y1) y1 = y;
      }
    }
    box = _box = <double>[x0, y0, x1, y1];
    return box;
  }

  static bool _ringContains(List ring, double lon, double lat) {
    var inside = false;
    var j = ring.length - 1;
    for (var i = 0; i < ring.length; j = i++) {
      final xi = (ring[i][0] as num).toDouble();
      final yi = (ring[i][1] as num).toDouble();
      final xj = (ring[j][0] as num).toDouble();
      final yj = (ring[j][1] as num).toDouble();
      if ((yi > lat) != (yj > lat) &&
          lon < (xj - xi) * (lat - yi) / (yj - yi) + xi) {
        inside = !inside;
      }
    }
    return inside;
  }

  /// True if the point lies inside this area. Holes are respected.
  bool contains(double latitude, double longitude) {
    final box = _bbox;
    if (longitude < box[0] ||
        longitude > box[2] ||
        latitude < box[1] ||
        latitude > box[3]) {
      return false;
    }
    for (final polygon in _boundary) {
      final rings = polygon as List;
      if (!_ringContains(rings[0] as List, longitude, latitude)) continue;
      var inHole = false;
      for (var r = 1; r < rings.length; r++) {
        if (_ringContains(rings[r] as List, longitude, latitude)) {
          inHole = true;
          break;
        }
      }
      if (!inHole) return true;
    }
    return false;
  }

  @override
  String toString() => '$id $name';
}

/// A province. Adds the capital.
class Province extends Area {
  Province._({
    required super.id,
    required super.name,
    required super.center,
    required super.boundary,
    required this.capital,
    super.population,
    super.populationYear,
  }) : super._(level: AreaLevel.province);

  final String? capital;
}

/// All of Burundi's administrative areas, loaded from `burundi-geo.json`.
class BurundiGeo {
  BurundiGeo._(this.provinces, this.all, this._byId);

  /// The 5 provinces.
  final List<Province> provinces;

  /// Every area, parents before children.
  final List<Area> all;

  final Map<String, Area> _byId;

  /// Reads the data from the downloaded file.
  factory BurundiGeo.fromJson(Map<String, dynamic> json) {
    final all = <Area>[];
    final byId = <String, Area>{};
    final provinces = <Province>[];

    LatLng centerOf(Map<String, dynamic> m) {
      final c = m['center'] as Map<String, dynamic>;
      return LatLng((c['latitude'] as num).toDouble(),
          (c['longitude'] as num).toDouble());
    }

    void register(Area a) {
      all.add(a);
      byId[a.id] = a;
      a.parent?.children.add(a);
    }

    Area build(Map<String, dynamic> m, AreaLevel level, Area? parent) {
      final stats = m['stats'] as Map<String, dynamic>?;
      final pop = stats?['population'] as Map<String, dynamic>?;
      final a = Area._(
        id: m['id'] as String,
        name: m['name'] as String,
        level: level,
        center: centerOf(m),
        boundary: m['boundary'] as List<dynamic>,
        parent: parent,
        population: (pop?['value'] as num?)?.toInt(),
        populationYear: (pop?['year'] as num?)?.toInt(),
      );
      register(a);
      return a;
    }

    for (final p in json['provinces'] as List<dynamic>) {
      final pm = p as Map<String, dynamic>;
      final stats = pm['stats'] as Map<String, dynamic>?;
      final pop = stats?['population'] as Map<String, dynamic>?;
      final province = Province._(
        id: pm['id'] as String,
        name: pm['name'] as String,
        center: centerOf(pm),
        boundary: pm['boundary'] as List<dynamic>,
        capital: pm['capital'] as String?,
        population: (pop?['value'] as num?)?.toInt(),
        populationYear: (pop?['year'] as num?)?.toInt(),
      );
      register(province);
      provinces.add(province);

      for (final c in pm['communes'] as List<dynamic>) {
        final cm = c as Map<String, dynamic>;
        final commune = build(cm, AreaLevel.commune, province);
        for (final z in cm['zones'] as List<dynamic>) {
          final zm = z as Map<String, dynamic>;
          final zone = build(zm, AreaLevel.zone, commune);
          for (final h in zm['hills_neighborhoods'] as List<dynamic>) {
            build(h as Map<String, dynamic>, AreaLevel.colline, zone);
          }
        }
      }
    }
    return BurundiGeo._(provinces, all, byId);
  }

  /// Reads the data from the text of `burundi-geo.json`.
  factory BurundiGeo.fromString(String text) =>
      BurundiGeo.fromJson(jsonDecode(text) as Map<String, dynamic>);

  /// Downloads the data from GitHub (or [url]).
  ///
  /// In a Flutter app you can also ship the file as an asset and use
  /// `BurundiGeo.fromString(await rootBundle.loadString(...))`.
  static Future<BurundiGeo> fetch({String url = burundiGeoUrl, http.Client? client}) async {
    final c = client ?? http.Client();
    try {
      final res = await c.get(Uri.parse(url));
      if (res.statusCode != 200) {
        throw http.ClientException('Could not load $url (${res.statusCode})');
      }
      return BurundiGeo.fromString(utf8.decode(res.bodyBytes));
    } finally {
      if (client == null) c.close();
    }
  }

  /// The area with this id, such as `GT-C03`, or null.
  Area? byId(String id) => _byId[id.trim().toUpperCase()];

  /// Areas whose id equals [text], or whose name matches it exactly (accents
  /// and case ignored). Pass [level] to narrow the result.
  List<Area> find(String text, {AreaLevel? level}) {
    final byIdHit = byId(text);
    if (byIdHit != null) {
      return level == null || byIdHit.level == level ? [byIdHit] : <Area>[];
    }
    final key = normalizeName(text);
    return all
        .where((a) =>
            normalizeName(a.name) == key && (level == null || a.level == level))
        .toList();
  }

  /// Areas whose name contains [text].
  List<Area> search(String text) {
    final key = normalizeName(text);
    if (key.isEmpty) return <Area>[];
    return all.where((a) => normalizeName(a.name).contains(key)).toList();
  }

  /// The areas that hold a point, from province down to the deepest match.
  /// An empty list means the point is outside Burundi.
  List<Area> locate(double latitude, double longitude) {
    final chain = <Area>[];
    Iterable<Area> level = provinces;
    while (true) {
      Area? hit;
      for (final a in level) {
        if (a.contains(latitude, longitude)) {
          hit = a;
          break;
        }
      }
      if (hit == null) break;
      chain.add(hit);
      level = hit.children;
    }
    return chain;
  }
}

/// Where a former commune is now.
class FormerCommune {
  FormerCommune._(this.name, this.formerProvince, this.now);

  final String name;
  final String formerProvince;
  final List<Successor> now;
}

/// A present commune that holds part of a former commune.
class Successor {
  const Successor(this.id, this.name, this.share);

  final String id;
  final String name;

  /// The part of the former area inside this commune, from 0 to 1.
  final double share;
}

/// The old-to-new lookup from `former-areas.json`.
class FormerAreas {
  FormerAreas._(this.communes);

  final List<FormerCommune> communes;

  factory FormerAreas.fromJson(Map<String, dynamic> json) {
    final list = <FormerCommune>[];
    for (final c in json['former_communes'] as List<dynamic>) {
      final m = c as Map<String, dynamic>;
      final now = <Successor>[
        for (final n in m['now'] as List<dynamic>)
          Successor(
            (n as Map<String, dynamic>)['id'] as String,
            n['name'] as String,
            (n['share'] as num).toDouble(),
          ),
      ];
      list.add(FormerCommune._(
          m['name'] as String, m['former_province'] as String, now));
    }
    return FormerAreas._(list);
  }

  factory FormerAreas.fromString(String text) =>
      FormerAreas.fromJson(jsonDecode(text) as Map<String, dynamic>);

  static Future<FormerAreas> fetch({String url = formerAreasUrl, http.Client? client}) async {
    final c = client ?? http.Client();
    try {
      final res = await c.get(Uri.parse(url));
      if (res.statusCode != 200) {
        throw http.ClientException('Could not load $url (${res.statusCode})');
      }
      return FormerAreas.fromString(utf8.decode(res.bodyBytes));
    } finally {
      if (client == null) c.close();
    }
  }

  /// Former communes with this name (accents and case ignored).
  List<FormerCommune> find(String name) {
    final key = normalizeName(name);
    return communes.where((c) => normalizeName(c.name) == key).toList();
  }
}
