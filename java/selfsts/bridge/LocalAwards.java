package selfsts.bridge;

import com.evacipated.cardcrawl.modthespire.lib.SpireInstrumentPatch;
import com.evacipated.cardcrawl.modthespire.lib.SpirePatch;
import com.megacrit.cardcrawl.unlock.UnlockTracker;
import javassist.CannotCompileException;
import javassist.expr.*;

// Only the eligibility checks inside the game's own award handler change.
// No achievement IDs, synthetic events or direct Steam writes.
@SpirePatch(clz=UnlockTracker.class, method="unlockAchievement", paramtypez={String.class})
public class LocalAwards {
    @SpireInstrumentPatch
    public static ExprEditor instrument() {
        final boolean enabled = "1".equals(System.getenv("APO_AWARDS"))
            && "1".equals(System.getenv("APO_STEAM"));
        System.out.println("[Apo] random-run achievements: " + enabled);
        return new ExprEditor() {
            public void edit(FieldAccess f) throws CannotCompileException {
                if (enabled && f.isReader() && f.getClassName().equals("com.megacrit.cardcrawl.core.Settings")
                    && f.getFieldName().equals("isModded")) f.replace("{ $_ = false; }");
            }
            public void edit(MethodCall m) throws CannotCompileException {
                if (enabled && m.getClassName().equals("com.megacrit.cardcrawl.core.Settings")
                    && m.getMethodName().equals("isStandardRun"))
                    m.replace("{ $_ = !com.megacrit.cardcrawl.core.Settings.isDailyRun && !com.megacrit.cardcrawl.core.Settings.isTrial; }");
            }
        };
    }
}
