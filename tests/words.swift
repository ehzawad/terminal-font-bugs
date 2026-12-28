// words [DIR...] : Bangla text that comes with macOS (names of languages, countries, currencies, time zones, emoji and app categories), one string per line. Test text without copying it.
import Foundation
var out=Set<String>()
let l=Locale(identifier:"bn_BD") as NSLocale
for c in Locale.isoLanguageCodes{ if let s=l.localizedString(forLanguageCode:c){out.insert(s)} }
for c in Locale.isoRegionCodes{ if let s=l.localizedString(forCountryCode:c){out.insert(s)} }
for c in Locale.isoCurrencyCodes{ if let s=l.localizedString(forCurrencyCode:c){out.insert(s)} }
for c in Locale.availableIdentifiers{ if let s=l.displayName(forKey:.identifier,value:c){out.insert(s)} }
for z in TimeZone.knownTimeZoneIdentifiers{ for st in [NSTimeZone.NameStyle.standard,.generic,.daylightSaving]{ if let s=TimeZone(identifier:z)?.localizedName(for:st,locale:Locale(identifier:"bn_BD")){out.insert(s)} } }
let f=DateFormatter(); f.locale=Locale(identifier:"bn_BD"); out.formUnion(f.monthSymbols+f.weekdaySymbols+f.eraSymbols+f.longEraSymbols+f.quarterSymbols+f.shortWeekdaySymbols)
let dirs=CommandLine.arguments.count>1 ? Array(CommandLine.arguments[1...]) : ["/System/Library/PrivateFrameworks/CoreEmoji.framework/Versions/A/Resources/bn.lproj","/System/Library/PrivateFrameworks/ProofReader.framework/Versions/A/Resources/bn.lproj"]
for d in dirs{ for n in (try? FileManager.default.contentsOfDirectory(atPath:d)) ?? []{ if let x=NSDictionary(contentsOfFile:d+"/"+n){ func walk(_ v:Any){ if let s=v as? String{out.insert(s)} else if let q=v as? NSDictionary{q.allValues.forEach(walk)} else if let q=v as? [Any]{q.forEach(walk)} }; walk(x) } } }
for s in out.sorted() where s.unicodeScalars.contains(where:{(0x985...0x9b9).contains($0.value)}){ print(s.replacingOccurrences(of:"\n",with:" ")) }
