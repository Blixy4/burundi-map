import 'package:burundi_geo/burundi_geo.dart';

Future<void> main() async {
  final geo = await BurundiGeo.fetch();

  for (final p in geo.provinces) {
    print('${p.id} ${p.name}: ${p.population} (${p.populationYear})');
  }

  // Which colline is this GPS position in?
  final chain = geo.locate(-3.3822, 29.3644);
  print(chain.map((a) => a.name).join(' > '));

  // Communes of one province.
  for (final c in geo.find('Gitega', level: AreaLevel.province).single.children) {
    print('${c.id} ${c.name}');
  }
}
