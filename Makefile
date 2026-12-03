.RECIPEPREFIX = >
all: rebuild

rebuild:
> sh tools/rebuild.sh

survey:
> sh tools/survey.sh

clean:
> rm -f ../work/banks-cv*/prg*_auto.s ../work/banks-cv*/prg*_auto.o ../work/banks-cv*/prg*_auto.bin ../work/banks-cv*/prg*.entries ../work/banks-cv*/fixed_entries.txt ../work/banks-cv*/bank7_entries.txt ../work/rebuilt-$SUF.nes ../work/rebuild-$SUF.log
