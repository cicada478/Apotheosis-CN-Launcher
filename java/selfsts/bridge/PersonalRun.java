package selfsts.bridge;
import com.evacipated.cardcrawl.modthespire.lib.SpirePatch;
import com.evacipated.cardcrawl.modthespire.lib.SpirePrefixPatch;
import com.megacrit.cardcrawl.core.Settings;
import com.megacrit.cardcrawl.dungeons.AbstractDungeon;
import com.megacrit.cardcrawl.screens.GameOverScreen;
import com.megacrit.cardcrawl.ui.buttons.ReturnToMenuButton;
import com.evacipated.cardcrawl.modthespire.lib.SpirePostfixPatch;

// The bridge passes a generated seed even for random starts.
@SpirePatch(clz=AbstractDungeon.class,method="update",paramtypez={})
public class PersonalRun {
    @SpirePatch(clz=com.megacrit.cardcrawl.ui.buttons.UnlockConfirmButton.class,method="update",paramtypez={})
    public static class Confirm {
        private static long next;
        @SpirePrefixPatch
        public static void prefix(com.megacrit.cardcrawl.ui.buttons.UnlockConfirmButton __instance) {
            if (!random || !Advisor.autoplay || !GameOverScreen.isVictory || AbstractDungeon.actNum!=3) return;
            long now=System.currentTimeMillis();
            if(next==0) next=now+2500;
            if(now>=next) {
                __instance.hb.clicked=true;
                next=now+2000;
                System.out.println("[Apo] confirming unlock");
            }
        }
    }
    // CommunicationMod's "proceed" skips the game's unlock and credits path.
    // Use the normal Act 3 result button, only in a won personal autoplay.
    @SpirePatch(clz=ReturnToMenuButton.class,method="update",paramtypez={})
    public static class Finish {
        private static long next;
        @SpirePostfixPatch
        public static void postfix(ReturnToMenuButton __instance) {
            if (!random || !Advisor.autoplay || !GameOverScreen.isVictory ||
                AbstractDungeon.actNum!=3 || AbstractDungeon.deathScreen==null ||
                AbstractDungeon.screen!=AbstractDungeon.CurrentScreen.DEATH) return;
            long now=System.currentTimeMillis();
            if (next==0) next=now+2800;
            if (now>=next) {
                __instance.hb.clicked=true;
                next=now+2300;
                System.out.println("[Apo] advancing victory summary");
            }
        }
    }
    private static final boolean random = "1".equals(System.getenv("APO_PERSONAL_RANDOM"));
    @SpirePrefixPatch
    public static void prefix() {
        if (random && !Settings.isDailyRun && !Settings.isTrial) Settings.seedSet=false;
    }
}
