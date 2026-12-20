#!/usr/bin/perl
# 9Office: poppler 26.x dung cu phap C++23 "lambda khong co ()":  [captures] -> T { ... }
# MSVC voi -std:c++20 (LibreOffice mac dinh) bao C2760 "'->' was unexpected here".
# Them "()" -> cach viet hop le tu C++11, y nghia khong doi. Chay trong thu muc poppler da giai nen.
use strict;
use warnings;
use File::Find;

my $total = 0;
find(sub {
    return unless /\.(?:cc|cpp|h|hh)$/;
    my $f = $_;
    open(my $in, '<:raw', $f) or die "$File::Find::name: $!";
    my $t = do { local $/; <$in> };
    close($in);
    # chi bat [..] dung ngay sau = ( , hoac return  -> chac chan la lambda, khong phai a[i]->b
    my $c = ($t =~ s/((?:=|\(|,|\breturn)\s*\[[^\[\]\(\)\{\};]*\])(\s*(?:mutable\s+)?->)/$1()$2/g);
    if ($c) {
        open(my $out, '>:raw', $f) or die "$File::Find::name: $!";
        print $out $t;
        close($out);
        $total += $c;
        print "  9Office cxx23-lambda: $File::Find::name ($c)\n";
    }
}, '.');
print "9Office cxx23-lambda: da sua $total cho\n";
exit 0;
