import 'dart:io';

import 'package:burundi_geo/burundi_geo.dart';
import 'package:test/test.dart';

void main() {
  // Reads the data file from the repository root, one folder up.
  final geo = BurundiGeo.fromString(File('../burundi-geo.json').readAsStringSync());

  test('counts', () {
    expect(geo.provinces.length, 5);
    expect(geo.all.where((a) => a.level == AreaLevel.commune).length, 42);
    expect(geo.all.where((a) => a.level == AreaLevel.zone).length, 451);
    expect(geo.all.where((a) => a.level == AreaLevel.colline).length, 3044);
  });

  test('province details', () {
    final gitega = geo.byId('GT') as Province;
    expect(gitega.name, 'Gitega');
    expect(gitega.capital, 'Gitega');
    expect(gitega.population, 2278215);
    expect(gitega.populationYear, 2024);
    expect(gitega.children.length, 9);
    expect(
        geo.provinces.fold<int>(0, (sum, p) => sum + (p.population ?? 0)),
        12332788);
  });

  test('commune population', () {
    final communes = geo.all.where((a) => a.level == AreaLevel.commune);
    expect(communes.every((c) => c.population != null), isTrue);
    expect(geo.byId('BJ-C10')!.population, 927907);
    expect(geo.byId('BH-C01-Z01')!.population, isNull);
    expect(communes.fold<int>(0, (sum, c) => sum + c.population!), 12332788);
  });

  test('find and search', () {
    expect(geo.find('mukaza', level: AreaLevel.commune).single.id, 'BJ-C09');
    expect(geo.find('BH-C01-Z01').single.name, 'Bisinde');
    expect(geo.find('GITEGA', level: AreaLevel.province).single.id, 'GT');
    expect(geo.search('bisinde').length, greaterThan(1));
    expect(normalizeName('Ntahangwa-Été'), 'ntahangwaete');
  });

  test('path', () {
    final colline = geo.byId('BH-C01-Z01-H01')!;
    expect(colline.fullName, 'Buhumuza > Butaganzwa > Bisinde > Bisinde');
  });

  test('locate', () {
    final chain = geo.locate(-3.3822, 29.3644);
    expect(chain.map((a) => a.id).toList(),
        ['BJ', 'BJ-C09', 'BJ-C09-Z03', 'BJ-C09-Z03-H03']);
    expect(geo.locate(0, 0), isEmpty);
  });

  test('every centre locates to its own area', () {
    for (final a in geo.all) {
      final chain = geo.locate(a.center.latitude, a.center.longitude);
      expect(chain.any((x) => x.id == a.id), isTrue, reason: a.id);
    }
  });

  test('former areas', () {
    final former = FormerAreas.fromString(
        File('../former-areas.json').readAsStringSync());
    expect(former.communes.length, 119);
    final bubanza = former.find('Bubanza').single;
    expect(bubanza.now.first.id, 'BJ-C01');
  });
}
