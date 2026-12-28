#!/usr/bin/osascript -l JavaScript
// make-profile.js name-of FONT.ttf                       prints the name that the font has inside
// make-profile.js wait-for FONT                          returns as soon as macOS knows a font of that name
// make-profile.js outdated FONT                          prints your profiles that take Bangla letters from another version of the font
// make-profile.js uses PROFILE                            prints yes if the profile takes Bangla letters from any version of the font
// make-profile.js make PROFILE OUT.terminal FONT         copies a profile and changes one thing: Bangla letters come from FONT
// make-profile.js check PROFILE FONT                     fails if the profile does not take Bangla letters from FONT
// Your own font stays for everything else, and your profiles are only read.
ObjC.import('AppKit'); ObjC.import('CoreText');
const domain = 'com.apple.Terminal', app = '/System/Applications/Utilities/Terminal.app/Contents/Resources/', manager = $.NSFileManager.defaultManager;
const known = name => !$.NSFont.fontWithNameSize(name, 12).isNil();
const fontOf = data => data.isNil() ? data : $.NSKeyedUnarchiver.unarchivedObjectOfClassFromDataError($.NSFont, data, null);
const ours = f => /^BanglaTerminal-/.test(f);
const profiles = () => $.NSUserDefaults.alloc.initWithSuiteName(domain).dictionaryForKey('Window Settings');
function standIns(font) {      // the fonts that a font asks for letters it does not have
  const list = font.isNil() ? font : font.fontDescriptor.objectForKey($.NSFontCascadeListAttribute);
  return list.isNil() ? [] : ObjC.unwrap(list).map(d => ObjC.unwrap(d.objectForKey($.NSFontNameAttribute)));
}
const jobs = {
  'name-of': file => {
    const all = ObjC.castRefToObject($.CTFontManagerCreateFontDescriptorsFromURL($.NSURL.fileURLWithPath(file)));
    if (all.isNil() || !all.count) throw new Error('cannot read ' + file);
    return ObjC.unwrap(all.objectAtIndex(0).objectForKey($.NSFontNameAttribute));
  },
  'wait-for': name => {
    for (let i = 0; i < 100 && !known(name); i++) $.NSRunLoop.currentRunLoop.runUntilDate($.NSDate.dateWithTimeIntervalSinceNow(0.1));
    if (!known(name)) throw new Error('macOS does not find the font ' + name);
  },
  outdated: name => {
    const all = profiles(), names = all.isNil() ? [] : ObjC.unwrap(all.allKeys).map(ObjC.unwrap);
    return names.filter(n => standIns(fontOf(all.objectForKey(n).objectForKey('Font'))).some(f => ours(f) && f !== name)).sort().join('\n');
  },
  uses: name => {
    const all = profiles(), p = all.isNil() ? all : all.objectForKey(name);
    return !p.isNil() && standIns(fontOf(p.objectForKey('Font'))).some(ours) ? 'yes' : '';
  },
  make: (source, out, name) => {
    const all = profiles();
    let p = all.isNil() ? all : all.objectForKey(source);
    if (p.isNil()) p = $.NSDictionary.dictionaryWithContentsOfFile(app + 'Initial Settings/' + source + '.terminal');   // built-in, never edited
    if (p.isNil()) throw new Error('cannot find your Terminal profile "' + source + '"');
    const data = p.objectForKey('Font'), font = data.isNil() ? $.NSFont.userFixedPitchFontOfSize(0) : fontOf(data);
    if (font.isNil()) throw new Error('cannot read the font of your Terminal profile "' + source + '"');
    const list = font.fontDescriptor.objectForKey($.NSFontCascadeListAttribute), others = list.isNil() ? [] : ObjC.unwrap(list).filter(d => !ours(ObjC.unwrap(d.objectForKey($.NSFontNameAttribute))));
    const bangla = $.NSFontDescriptor.fontDescriptorWithFontAttributes($({ NSFontNameAttribute: name }));
    const both = font.fontDescriptor.fontDescriptorByAddingAttributes($({ NSCTFontCascadeListAttribute: $([bangla, ...others]) })), m = p.mutableCopy;
    m.setObjectForKey($.NSKeyedArchiver.archivedDataWithRootObjectRequiringSecureCodingError($.NSFont.fontWithDescriptorSize(both, font.pointSize), true, null), 'Font');
    m.setObjectForKey($(out).lastPathComponent.stringByDeletingPathExtension, 'name');      // Terminal names a profile after its file
    if (!m.writeToFileAtomically(out, true)) throw new Error('cannot write ' + out);
  },
  check: (profile, name) => {
    for (let i = 0; i < 20; i++, $.NSThread.sleepForTimeInterval(0.1)) {
      const all = profiles(), p = all.isNil() ? all : all.objectForKey(profile);
      if (!p.isNil() && standIns(fontOf(p.objectForKey('Font')))[0] === name) return;
    }
    throw new Error('"' + profile + '" does not use ' + name);
  }
};
function run([job, ...rest]) {
  // Terminal's own SF Mono is private to Terminal.app; make it visible here so that font settings can be read
  const fonts = manager.contentsOfDirectoryAtPathError(app + 'Fonts', null);
  if (!fonts.isNil()) ObjC.deepUnwrap(fonts).forEach(f => $.CTFontManagerRegisterFontsForURL($.NSURL.fileURLWithPath(app + 'Fonts/' + f), 1, null));
  return jobs[job](...rest);
}
